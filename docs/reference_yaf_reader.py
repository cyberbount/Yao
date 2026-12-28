"""Independent minimal reference verifier/extractor for the YAF (YAO2, .yaf/.yao) format spec.

This module intentionally does NOT import anything from the `yao` package.
It implements `docs/YAF_FORMAT_SPEC.md` independently using Python stdlib,
`cryptography`, and `argon2-cffi` to validate specification completeness,
secure pre-commit staging, and archive interoperability.
"""

from __future__ import annotations

import argparse
import base64
import binascii
import getpass
import hashlib
import hmac
import json
import os
import shutil
import stat
import struct
import sys
import tempfile
from pathlib import Path, PurePosixPath

from argon2.low_level import Type, hash_secret_raw
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MAGIC_YAO2 = b"YAO2"
U32 = struct.Struct(">I")
U64 = struct.Struct(">Q")
FRAME_PREFIX = struct.Struct(">cQI")
INNER_RECORD = struct.Struct(">cHQII")

HEADER_LIMIT = 128 * 1024
TRAILER_LIMIT = 256 * 1024
MAX_PATH_BYTES = 32 * 1024
MIN_CHUNK_SIZE = 64 * 1024
MAX_CHUNK_SIZE = 16 * 1024 * 1024
MAX_RECORDS = 1 << 32
MAX_ARCHIVE_BYTES = 1 << 42
MAX_KDF_BUDGET = 1024 * 1024


class ReferenceFormatError(Exception):
    """Raised when an archive violates the YAF / YAO2 specification."""


class ReferenceAuthError(Exception):
    """Raised when password or AEAD authentication fails."""


def _strict_json_loads(raw_bytes: bytes) -> dict:
    def no_dups(pairs):
        out = {}
        for k, v in pairs:
            if k in out:
                raise ReferenceFormatError(f"Duplicate JSON key: {k}")
            out[k] = v
        return out

    try:
        obj = json.loads(raw_bytes.decode("utf-8", errors="strict"), object_pairs_hook=no_dups)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ReferenceFormatError("Invalid UTF-8/JSON block") from exc
    if not isinstance(obj, dict):
        raise ReferenceFormatError("Expected JSON object")
    return obj


def _strict_int(val: object, minimum: int | None = None, maximum: int | None = None) -> int:
    if isinstance(val, bool) or not isinstance(val, int):
        raise ReferenceFormatError("Expected strict integer")
    if minimum is not None and val < minimum:
        raise ReferenceFormatError("Integer below minimum")
    if maximum is not None and val > maximum:
        raise ReferenceFormatError("Integer above maximum")
    return val


def _b64d(text: object, expected_len: int) -> bytes:
    if not isinstance(text, str):
        raise ReferenceFormatError("Expected base64 string")
    try:
        raw = base64.b64decode(text.encode("ascii"), validate=True)
    except (UnicodeEncodeError, binascii.Error) as exc:
        raise ReferenceFormatError("Invalid base64 string") from exc
    if len(raw) != expected_len:
        raise ReferenceFormatError("Decoded base64 length mismatch")
    return raw


def _read_exact(fh, n: int) -> bytes:
    data = fh.read(n)
    if len(data) != n:
        raise ReferenceFormatError("Unexpected end of archive")
    return data


def _safe_rel_path(raw: str) -> str:
    if not raw or "\\" in raw or "\x00" in raw or raw == ".":
        raise ReferenceFormatError("Unsafe relative path")
    p = PurePosixPath(raw)
    if p.is_absolute() or p.as_posix() != raw or any(part in ("", ".", "..") for part in p.parts):
        raise ReferenceFormatError("Path traversal or non-canonical relative path")
    return p.as_posix()


def _is_reparse_or_symlink(path: Path) -> bool:
    if path.is_symlink():
        return True
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if getattr(st, "st_reparse_tag", 0):
        return True
    reparse_attr = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x0400)
    return bool(getattr(st, "st_file_attributes", 0) & reparse_attr)


def _validate_dest_ancestors_no_symlinks(dest: Path) -> None:
    expanded = dest.expanduser()
    if expanded.is_absolute():
        cur = Path(expanded.anchor)
        prefixes = [cur]
        parts = expanded.parts[1:]
    else:
        cwd = Path.cwd()
        cur = Path(cwd.anchor)
        prefixes = [cur]
        for part in cwd.parts[1:]:
            cur = cur / part
            prefixes.append(cur)
        parts = expanded.parts
    for part in parts:
        if part in ("", "."):
            continue
        cur = cur / part
        prefixes.append(cur)
    for candidate in prefixes:
        if _is_reparse_or_symlink(candidate):
            raise ReferenceFormatError(
                f"Destination or ancestor is a symlink/reparse point: {candidate}"
            )


def _commit_staging_atomic_checked(staging: Path, dest: Path, *, overwrite: bool) -> None:
    """Commit verified files from staging into dest after preflight conflict & symlink checks."""
    _validate_dest_ancestors_no_symlinks(dest)
    items = sorted(staging.rglob("*"))
    seen_case: dict[str, str] = {}
    for item in items:
        rel_str = item.relative_to(staging).as_posix()
        folded = rel_str.casefold()
        if folded in seen_case and seen_case[folded] != rel_str:
            raise ReferenceFormatError(f"Case-insensitive collision inside archive: {rel_str}")
        seen_case[folded] = rel_str
        out_path = dest / item.relative_to(staging)
        for ancestor in (out_path, *out_path.parents):
            if ancestor == dest.parent:
                break
            if _is_reparse_or_symlink(ancestor):
                raise ReferenceFormatError(f"Symlink detected at destination: {ancestor}")
        if out_path.exists():
            if item.is_dir() and not out_path.is_dir():
                raise ReferenceFormatError(f"Destination path conflict: {out_path}")
            if item.is_file() and (not overwrite or out_path.is_dir()):
                raise ReferenceFormatError(f"Destination already exists: {out_path}")

    for item in items:
        out_path = dest / item.relative_to(staging)
        if item.is_dir():
            out_path.mkdir(parents=True, exist_ok=True)
            continue
        out_path.parent.mkdir(parents=True, exist_ok=True)
        if overwrite:
            os.replace(item, out_path)
        else:
            if out_path.exists():
                raise ReferenceFormatError(f"Destination already exists: {out_path}")
            shutil.copy2(item, out_path)


def verify_and_extract_yaf(
    archive_path: str | Path,
    password: str,
    destination: str | Path | None = None,
    *,
    overwrite: bool = False,
) -> dict:
    """Independently verify (and optionally extract) a YAF (.yaf/.yao, magic YAO2) file.

    Extraction is staged strictly in a temporary directory (mode 0o700 on POSIX)
    and is NEVER committed to `destination` until every frame, Trailer 'T',
    stream SHA-256 digest, expected size, and trailing-EOF checks pass.
    """
    if not password:
        raise ValueError("Password required")
    arc = Path(archive_path)
    dest = Path(destination).expanduser() if destination is not None else None
    if dest is not None:
        _validate_dest_ancestors_no_symlinks(dest)

    with arc.open("rb") as fh:
        magic = _read_exact(fh, 4)
        if magic != MAGIC_YAO2:
            raise ReferenceFormatError("Not a YAF/YAO2 archive")
        hdr_len = U32.unpack(_read_exact(fh, 4))[0]
        if hdr_len < 2 or hdr_len > HEADER_LIMIT:
            raise ReferenceFormatError("Invalid header length")
        hdr_bytes = _read_exact(fh, hdr_len)

        header = _strict_json_loads(hdr_bytes)
        if set(header.keys()) != {"format", "version", "archive_id", "chunk_size", "cipher", "kdf"}:
            raise ReferenceFormatError("Invalid HeaderJSON schema")
        if header["format"] != "YAO" or _strict_int(header["version"]) != 2:
            raise ReferenceFormatError("Invalid YAF/YAO2 version")
        if header["cipher"] != "AES-256-GCM":
            raise ReferenceFormatError("Unsupported cipher")
        _b64d(header["archive_id"], 16)
        chunk_size = _strict_int(header["chunk_size"], MIN_CHUNK_SIZE, MAX_CHUNK_SIZE)
        kdf = header["kdf"]
        if not isinstance(kdf, dict) or set(kdf.keys()) != {"name", "salt", "params"}:
            raise ReferenceFormatError("Invalid KDF object")
        if kdf["name"] != "argon2id":
            raise ReferenceFormatError("Unsupported KDF")
        salt = _b64d(kdf["salt"], 16)
        p = kdf["params"]
        if not isinstance(p, dict) or set(p.keys()) != {"time_cost", "memory_cost_kib", "parallelism", "hash_length"}:
            raise ReferenceFormatError("Invalid Argon2id params object")
        t_cost = _strict_int(p["time_cost"], 1, 10)
        m_cost = _strict_int(p["memory_cost_kib"], 8192, 256 * 1024)
        lanes = _strict_int(p["parallelism"], 1, 8)
        h_len = _strict_int(p["hash_length"], 32, 32)
        if t_cost * m_cost > MAX_KDF_BUDGET:
            raise ReferenceFormatError("KDF cost exceeds budget")

        hdr_hash = hashlib.sha256(hdr_bytes).digest()
        master_key = hash_secret_raw(
            password.encode("utf-8"),
            salt,
            time_cost=t_cost,
            memory_cost=m_cost,
            parallelism=lanes,
            hash_len=h_len,
            type=Type.ID,
        )
        try:
            enc_key = HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=hdr_hash,
                info=b"YAO2-RECORD-AEAD",
            ).derive(master_key)
            manifest_key = HKDF(
                algorithm=hashes.SHA256(),
                length=32,
                salt=hdr_hash,
                info=b"YAO2-TRAILER-AEAD",
            ).derive(master_key)
        finally:
            del master_key

        enc_aead = AESGCM(enc_key)
        man_aead = AESGCM(manifest_key)
        stream_hasher = hashlib.sha256(MAGIC_YAO2 + U32.pack(hdr_len) + hdr_bytes)

        min_r_ct = INNER_RECORD.size + 1 + 16
        max_r_ct = INNER_RECORD.size + MAX_PATH_BYTES + chunk_size + 16
        min_t_ct = 2 + 16
        max_t_ct = TRAILER_LIMIT + 16

        dir_paths: set[str] = set()
        file_paths: set[str] = set()
        next_chunk: dict[str, int] = {}
        expected_sizes: dict[str, int] = {}
        received_sizes: dict[str, int] = {}
        total_bytes = 0
        expected_seq = 0

        staging: Path | None = None
        if dest is not None:
            dest.parent.mkdir(parents=True, exist_ok=True)
            staging = Path(tempfile.mkdtemp(prefix=".yao-ref-staging-", dir=dest.parent))
            if os.name == "posix":
                os.chmod(staging, 0o700)

        open_handles: dict[str, object] = {}
        try:
            while True:
                prefix_bytes = _read_exact(fh, FRAME_PREFIX.size)
                ftype, seq_idx, ct_len = FRAME_PREFIX.unpack(prefix_bytes)
                if seq_idx != expected_seq:
                    raise ReferenceFormatError("Sequence index mismatch")

                if ftype == b"R":
                    if expected_seq >= MAX_RECORDS or not (min_r_ct <= ct_len <= max_r_ct):
                        raise ReferenceFormatError("Invalid record frame length")
                    ct_and_tag = _read_exact(fh, ct_len)
                    stream_hasher.update(prefix_bytes)
                    stream_hasher.update(ct_and_tag)
                    nonce = b"Y2RC" + U64.pack(seq_idx)
                    aad = hdr_hash + prefix_bytes
                    try:
                        pt = enc_aead.decrypt(nonce, ct_and_tag, aad)
                    except InvalidTag as exc:
                        raise ReferenceAuthError("Record GCM authentication failed") from exc

                    if len(pt) < INNER_RECORD.size + 1:
                        raise ReferenceFormatError("Inner record too short")
                    kind, path_len, fsize, cidx, dlen = INNER_RECORD.unpack_from(pt, 0)
                    if path_len == 0 or path_len > MAX_PATH_BYTES or dlen > chunk_size:
                        raise ReferenceFormatError("Inner record bounds invalid")
                    if len(pt) != INNER_RECORD.size + path_len + dlen:
                        raise ReferenceFormatError("Inner record trailing bytes")
                    raw_path = pt[INNER_RECORD.size : INNER_RECORD.size + path_len]
                    data = pt[INNER_RECORD.size + path_len :]
                    try:
                        rel = _safe_rel_path(raw_path.decode("utf-8", errors="strict"))
                    except UnicodeDecodeError as exc:
                        raise ReferenceFormatError("Invalid UTF-8 path") from exc
                    if kind == b"D":
                        if fsize != 0 or cidx != 0 or dlen != 0:
                            raise ReferenceFormatError("Invalid directory record")
                        if rel in dir_paths or rel in file_paths:
                            raise ReferenceFormatError("Duplicate directory path")
                        dir_paths.add(rel)
                        if staging is not None:
                            (staging / Path(*PurePosixPath(rel).parts)).mkdir(
                                parents=True, exist_ok=True
                            )
                    elif kind == b"F":
                        if rel in dir_paths or cidx != next_chunk.get(rel, 0):
                            raise ReferenceFormatError("File path conflict or chunk mismatch")
                        if rel not in expected_sizes:
                            if fsize == 0 and (cidx != 0 or dlen != 0):
                                raise ReferenceFormatError("Invalid empty file record")
                            file_paths.add(rel)
                            expected_sizes[rel] = fsize
                            received_sizes[rel] = 0
                        elif expected_sizes[rel] != fsize:
                            raise ReferenceFormatError("Inconsistent file size across chunks")
                        next_chunk[rel] = cidx + 1
                        received_sizes[rel] += dlen
                        if received_sizes[rel] > expected_sizes[rel]:
                            raise ReferenceFormatError("File exceeds expected size")
                        total_bytes += dlen
                        if total_bytes > MAX_ARCHIVE_BYTES:
                            raise ReferenceFormatError("Archive exceeds max byte limit")
                        if staging is not None:
                            staged_file = staging / Path(*PurePosixPath(rel).parts)
                            staged_file.parent.mkdir(parents=True, exist_ok=True)
                            handle = open_handles.get(rel)
                            if handle is None:
                                handle = staged_file.open("wb")
                                open_handles[rel] = handle
                            if data:
                                handle.write(data)
                    else:
                        raise ReferenceFormatError("Unknown inner kind")
                    expected_seq += 1
                    continue

                if ftype == b"T":
                    if not (min_t_ct <= ct_len <= max_t_ct):
                        raise ReferenceFormatError("Invalid trailer frame length")
                    ct_and_tag = _read_exact(fh, ct_len)
                    if fh.read(1) != b"":
                        raise ReferenceFormatError("Trailing bytes after trailer")
                    nonce_t = b"Y2TR" + U64.pack(seq_idx)
                    aad_t = hdr_hash + prefix_bytes
                    try:
                        trailer_pt = man_aead.decrypt(nonce_t, ct_and_tag, aad_t)
                    except InvalidTag as exc:
                        raise ReferenceAuthError("Trailer GCM authentication failed") from exc
                    trailer = _strict_json_loads(trailer_pt)
                    req_keys = {
                        "created_at",
                        "source_count",
                        "source_names",
                        "source_names_truncated",
                        "record_count",
                        "files",
                        "directories",
                        "bytes_original",
                        "skipped",
                        "stream_sha256",
                    }
                    if set(trailer.keys()) != req_keys:
                        raise ReferenceFormatError("Invalid TrailerJSON keys")
                    if _strict_int(trailer["record_count"], minimum=0) != expected_seq:
                        raise ReferenceFormatError("Record count mismatch")
                    if _strict_int(trailer["files"], minimum=0) != len(file_paths):
                        raise ReferenceFormatError("File count mismatch")
                    if _strict_int(trailer["directories"], minimum=0) != len(dir_paths):
                        raise ReferenceFormatError("Directory count mismatch")
                    if _strict_int(trailer["bytes_original"], minimum=0) != total_bytes:
                        raise ReferenceFormatError("Total byte count mismatch")
                    if not isinstance(trailer["stream_sha256"], str) or not hmac.compare_digest(
                        trailer["stream_sha256"], stream_hasher.hexdigest()
                    ):
                        raise ReferenceFormatError("Stream SHA-256 digest mismatch")
                    for rel, exp_sz in expected_sizes.items():
                        if received_sizes[rel] != exp_sz:
                            raise ReferenceFormatError(f"Incomplete file data: {rel}")

                    for handle in open_handles.values():
                        handle.close()
                    open_handles.clear()

                    if staging is not None and dest is not None:
                        for rel, exp_sz in expected_sizes.items():
                            sp = staging / Path(*PurePosixPath(rel).parts)
                            if not sp.is_file() or sp.stat().st_size != exp_sz:
                                raise ReferenceFormatError(f"Staged size mismatch: {rel}")
                        dest.mkdir(parents=True, exist_ok=True)
                        _commit_staging_atomic_checked(staging, dest, overwrite=overwrite)

                    return {
                        "header": header,
                        "trailer": trailer,
                        "files": len(file_paths),
                        "directories": len(dir_paths),
                        "bytes_original": total_bytes,
                    }

                raise ReferenceFormatError(f"Unknown frame type: {ftype!r}")
        finally:
            for handle in open_handles.values():
                handle.close()
            if staging is not None and staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
            del enc_key, manifest_key


verify_and_extract_yao2 = verify_and_extract_yaf


def main() -> int:
    parser = argparse.ArgumentParser(description="Independent YAF (YAO2, .yaf/.yao) reference verifier/extractor")
    parser.add_argument("archive", help="Path to .yaf / .yao archive file")
    parser.add_argument("--extract", default=None, help="Optional destination folder to extract after full verification")
    parser.add_argument("--overwrite", action="store_true", help="Allow overwriting existing destination files")
    parser.add_argument("--password-stdin", action="store_true", help="Read password from stdin")
    args = parser.parse_args()
    password = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else getpass.getpass("Password: ")
    info = verify_and_extract_yaf(args.archive, password, args.extract, overwrite=args.overwrite)
    print(json.dumps({
        "format": "YAF",
        "verified": True,
        "files": info["files"],
        "directories": info["directories"],
        "bytes_original": info["bytes_original"],
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
