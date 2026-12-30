"""Emit SHA256SUMS.txt and release_provenance.json traceable directly to PY_APP source of truth."""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _compute_source_tree_manifest(root: Path) -> tuple[str, dict[str, str]]:
    """Compute a deterministic SHA-256 manifest over all staged core runtime & packaging files."""
    entries: dict[str, str] = {}
    include_dirs = ("yao", "ui", "packaging", "tests")
    include_root = (
        "app.py",
        "LICENSE",
        "README.md",
        "AGENTS.md",
        "pyproject.toml",
        "requirements.txt",
        "requirements-build.lock",
    )
    include_docs = (
        "docs/YAF_FORMAT_SPEC.md",
        "docs/reference_yaf_reader.py",
        "docs/BUILD_AND_RECOVERY.md",
        "docs/WINDOWS_NATIVE_CHECKLIST.md",
    )

    for rel in include_root:
        p = root / rel
        if p.is_file():
            entries[rel] = _sha256_file(p)
    for rel in include_docs:
        p = root / rel
        if p.is_file():
            entries[rel] = _sha256_file(p)
    for dname in include_dirs:
        d = root / dname
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                rel = p.relative_to(root).as_posix()
                entries[rel] = _sha256_file(p)

    manifest_hash = hashlib.sha256()
    for rel in sorted(entries):
        manifest_hash.update(f"{entries[rel]}  {rel}\n".encode())
    return manifest_hash.hexdigest(), dict(sorted(entries.items()))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True)
    parser.add_argument("--source-of-truth", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--inno-version", default="")
    parser.add_argument("--git-commit", default="")
    parser.add_argument("--git-branch", default="")
    parser.add_argument("--git-dirty", default="unknown")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    release_dir = root / "release"
    release_dir.mkdir(parents=True, exist_ok=True)

    ver = args.version
    artifact_rel_paths = [
        f"release/Yao-{ver}-Setup-x64.exe",
        f"release/Yao-{ver}-Portable-x64.zip",
        "dist/Yao/Yao.exe",
        "dist/yao-cli/yao-cli.exe",
    ]
    artifacts: dict[str, dict[str, object]] = {}
    checksum_lines: list[str] = []
    for rel in artifact_rel_paths:
        p = root / rel
        if p.is_file():
            digest = _sha256_file(p)
            artifacts[rel] = {
                "size_bytes": p.stat().st_size,
                "sha256": digest,
            }
            label = p.name if rel.startswith("release/") else rel
            checksum_lines.append(f"{digest}  {label}")

    (release_dir / "SHA256SUMS.txt").write_text(
        "\n".join(checksum_lines) + "\n", encoding="utf-8"
    )

    tree_sha256, file_hashes = _compute_source_tree_manifest(root)

    payload = {
        "app_name": "Yao Encrypted Backup",
        "app_version": ver,
        "built_at_utc": datetime.now(UTC).isoformat(),
        "source_of_truth": args.source_of_truth,
        "git_branch": args.git_branch,
        "git_head_commit": args.git_commit,
        "git_working_tree_dirty": args.git_dirty,
        "source_tree_file_count": len(file_hashes),
        "source_tree_sha256": tree_sha256,
        "reproducibility_level": "reproducible theo frozen environment (exact pinned versions in requirements-build.lock, without pip --require-hashes)",
        "platform": f"{platform.system()} {platform.release()} ({platform.version()}) {platform.machine()}",
        "python_version": platform.python_version(),
        "python_architecture": platform.architecture()[0],
        "inno_setup_version": args.inno_version,
        "locked_dependencies": {
            "PySide6": version("PySide6"),
            "shiboken6": version("shiboken6"),
            "cryptography": version("cryptography"),
            "cffi": version("cffi"),
            "argon2-cffi": version("argon2-cffi"),
            "argon2-cffi-bindings": version("argon2-cffi-bindings"),
            "pyinstaller": version("pyinstaller"),
            "pyinstaller-hooks-contrib": version("pyinstaller-hooks-contrib"),
            "pefile": version("pefile"),
        },
        "artifacts": artifacts,
        "source_sha256": file_hashes,
    }
    prov_path = release_dir / "release_provenance.json"
    prov_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"Wrote {prov_path} (source_tree_sha256={tree_sha256[:16]}... across {len(file_hashes)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
