"""Minimal standalone CLI built directly on Yao Core Library (no PySide6 dependency)."""

from __future__ import annotations

import argparse
import getpass
import json
import sys
from pathlib import Path

from . import __version__ as APP_VERSION
from .archive import (
    ARCHIVE_EXTENSION,
    ARCHIVE_FORMAT_NAME,
    ARCHIVE_FORMAT_SHORT,
    ARCHIVE_FORMAT_VERSION,
    DEFAULT_CHUNK_SIZE,
    MAGIC_YAO1,
    MAGIC_YAO2,
    TASK_CANCELLED,
    TASK_FAILED,
    VERIFY_FAILED,
    VERIFY_NOT_VERIFIED,
    create_backup,
    detect_backup_kind,
    read_archive_info,
    restore_backup,
    verify_archive,
)
from .errors import (
    AuthenticationError,
    InvalidArchiveError,
    MetadataMismatchError,
    RestoreCommitError,
    RollbackFailedError,
    TaskCancelledError,
    UnsafePathError,
    YaoError,
)
from .folder_backup import (
    PAYLOAD_NAME,
    read_folder_metadata,
    restore_folder_backup,
    verify_folder_backup,
)


def _resolve_archive_payload(path_str: str) -> tuple[Path, str]:
    """Detect archive container kind by content/structure and return (payload_file, kind)."""
    p = Path(path_str).expanduser()
    kind = detect_backup_kind(p)
    if kind == "FOLDER":
        return p / PAYLOAD_NAME, "FOLDER"
    return p, kind


def _read_password(
    *, confirm: bool = False, from_stdin: bool = False, label: str = "Mật khẩu: "
) -> str:
    if from_stdin:
        pw = sys.stdin.readline().rstrip("\r\n")
        if confirm:
            pw2 = sys.stdin.readline().rstrip("\r\n")
            if pw != pw2:
                raise ValueError("Mật khẩu xác nhận không khớp.")
        return pw
    pw = getpass.getpass(label)
    if confirm:
        pw2 = getpass.getpass("Nhập lại mật khẩu: ")
        if pw != pw2:
            raise ValueError("Mật khẩu xác nhận không khớp.")
    return pw


def _classify_error(exc: Exception) -> tuple[str, str, str]:
    """Return (task_status, verification_status, error_category) cleanly."""
    if isinstance(exc, TaskCancelledError):
        return TASK_CANCELLED, VERIFY_NOT_VERIFIED, "cancelled"
    if isinstance(exc, AuthenticationError):
        return TASK_FAILED, VERIFY_FAILED, "cryptographic"
    if isinstance(exc, MetadataMismatchError):
        return TASK_FAILED, VERIFY_FAILED, "metadata_mismatch"
    if isinstance(exc, RollbackFailedError):
        return TASK_FAILED, VERIFY_NOT_VERIFIED, "rollback_failed"
    if isinstance(exc, RestoreCommitError):
        return TASK_FAILED, VERIFY_NOT_VERIFIED, "io_commit"
    if isinstance(exc, UnsafePathError):
        return TASK_FAILED, VERIFY_NOT_VERIFIED, "unsafe_path"
    if isinstance(exc, InvalidArchiveError):
        return TASK_FAILED, VERIFY_FAILED, "archive_format"
    if isinstance(exc, (ValueError, FileExistsError, FileNotFoundError)):
        return TASK_FAILED, VERIFY_NOT_VERIFIED, "business_rule"
    return TASK_FAILED, VERIFY_NOT_VERIFIED, "io_error"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="yao-cli",
        description="Công cụ dòng lệnh Yao Archive Format (YAF, .yaf) — độc lập với giao diện PySide6.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser(
        "version",
        help="Hiển thị phiên bản ứng dụng và các định dạng YAF/cũ được hỗ trợ.",
    )

    p_info = sub.add_parser(
        "info",
        help="Đọc thông tin Header xem trước của bản sao lưu (.yaf, .yao hoặc thư mục cũ).",
    )
    p_info.add_argument("archive", help="Đường dẫn tệp .yaf/.yao hoặc thư mục bản sao.")

    p_verify = sub.add_parser(
        "verify",
        help="Kiểm tra toàn vẹn mật mã của bản sao lưu (.yaf, .yao hoặc thư mục cũ).",
    )
    p_verify.add_argument("archive", help="Đường dẫn tệp .yaf/.yao hoặc thư mục bản sao.")
    p_verify.add_argument("--password-stdin", action="store_true", help="Đọc mật khẩu từ stdin.")
    p_verify.add_argument(
        "--allow-high-kdf",
        action="store_true",
        help="Cho phép đọc tường minh YAO1 cũ có tham số KDF vượt giới hạn hiện hành.",
    )

    p_backup = sub.add_parser(
        "backup",
        help="Tạo tệp sao lưu đơn chuẩn YAF (.yaf, magic YAO2).",
    )
    p_backup.add_argument("output", help="Đường dẫn tệp .yaf đầu ra.")
    p_backup.add_argument("sources", nargs="+", help="Một hoặc nhiều tệp/thư mục nguồn.")
    p_backup.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE, help="Kích thước chunk (byte).")
    p_backup.add_argument("--overwrite", action="store_true", help="Cho phép ghi đè tệp đầu ra nếu đã tồn tại.")
    p_backup.add_argument("--password-stdin", action="store_true", help="Đọc 2 dòng mật khẩu từ stdin.")

    p_restore = sub.add_parser(
        "restore",
        help="Giải mã, xác thực và khôi phục bản sao lưu (.yaf, .yao hoặc thư mục cũ).",
    )
    p_restore.add_argument("archive", help="Đường dẫn tệp .yaf/.yao hoặc thư mục bản sao.")
    p_restore.add_argument("destination", help="Thư mục đích khôi phục.")
    p_restore.add_argument("--overwrite", action="store_true", help="Cho phép ghi đè tệp trùng tên tại đích.")
    p_restore.add_argument("--password-stdin", action="store_true", help="Đọc mật khẩu từ stdin.")
    p_restore.add_argument(
        "--allow-high-kdf",
        action="store_true",
        help="Cho phép đọc tường minh YAO1 cũ có tham số KDF vượt giới hạn hiện hành.",
    )

    args = parser.parse_args(argv)
    try:
        if args.command == "version":
            print(
                json.dumps(
                    {
                        "app_version": APP_VERSION,
                        "format_name": ARCHIVE_FORMAT_NAME,
                        "format_short": ARCHIVE_FORMAT_SHORT,
                        "default_extension": ARCHIVE_EXTENSION,
                        "archive_format_version": ARCHIVE_FORMAT_VERSION,
                        "magic": MAGIC_YAO2.decode("ascii"),
                        "supported_read_formats": [
                            f"{ARCHIVE_FORMAT_SHORT} ({ARCHIVE_EXTENSION}, .yao, magic {MAGIC_YAO2.decode('ascii')})",
                            f"YAO1 (legacy, magic {MAGIC_YAO1.decode('ascii')})",
                            "Yao backup folder (data.enc + metadata.json)",
                        ],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0

        if args.command == "info":
            payload, kind = _resolve_archive_payload(args.archive)
            info = read_archive_info(payload)
            info["container_kind"] = kind
            if kind == "FOLDER":
                info["folder_preview"] = read_folder_metadata(args.archive)
            print(json.dumps(info, ensure_ascii=False, indent=2))
            return 0

        if args.command == "verify":
            pw = _read_password(from_stdin=args.password_stdin)
            payload, kind = _resolve_archive_payload(args.archive)
            if kind == "FOLDER":
                stats = verify_folder_backup(
                    args.archive, pw, allow_legacy_high_kdf=args.allow_high_kdf
                )
            else:
                stats = verify_archive(
                    payload, pw, allow_legacy_high_kdf=args.allow_high_kdf
                )
            for w in stats.warnings:
                print(f"[CẢNH BÁO] {w}", file=sys.stderr)
            out = {
                "format": stats.archive_format,
                "archive_version": stats.archive_version,
                "task_status": stats.task_status,
                "verification_status": stats.verification_status,
                "package_integrity_verified": stats.package_integrity_verified,
                "files": stats.files,
                "directories": stats.directories,
                "bytes": stats.bytes_written,
                "skipped": stats.skipped,
                "failed": stats.failed,
                "warnings": stats.warnings,
                "elapsed_seconds": round(stats.elapsed_seconds, 4),
            }
            if stats.trailer_metadata:
                out["verified_metadata"] = stats.trailer_metadata
            print(json.dumps(out, ensure_ascii=False))
            return 0

        if args.command == "backup":
            pw = _read_password(
                confirm=True,
                from_stdin=args.password_stdin,
                label="Mật khẩu bảo vệ bản sao (tối thiểu 12 ký tự): ",
            )
            stats = create_backup(
                args.sources,
                args.output,
                pw,
                chunk_size=args.chunk_size,
                overwrite=args.overwrite,
            )
            for w in stats.warnings:
                print(f"[CẢNH BÁO] {w}", file=sys.stderr)
            print(
                json.dumps(
                    {
                        "format": stats.archive_format,
                        "extension": ARCHIVE_EXTENSION,
                        "archive_id": stats.archive_id,
                        "archive_version": stats.archive_version,
                        "task_status": stats.task_status,
                        "verification_status": stats.verification_status,
                        "files": stats.files,
                        "directories": stats.directories,
                        "bytes": stats.bytes_read,
                        "skipped": stats.skipped,
                        "failed": stats.failed,
                        "warnings": stats.warnings,
                        "elapsed_seconds": round(stats.elapsed_seconds, 4),
                    },
                    ensure_ascii=False,
                )
            )
            return 0

        if args.command == "restore":
            pw = _read_password(from_stdin=args.password_stdin)
            payload, kind = _resolve_archive_payload(args.archive)
            if kind == "FOLDER":
                stats = restore_folder_backup(
                    args.archive,
                    args.destination,
                    pw,
                    overwrite=args.overwrite,
                    allow_legacy_high_kdf=args.allow_high_kdf,
                )
            else:
                stats = restore_backup(
                    payload,
                    args.destination,
                    pw,
                    overwrite=args.overwrite,
                    allow_legacy_high_kdf=args.allow_high_kdf,
                )
            for w in stats.warnings:
                print(f"[CẢNH BÁO] {w}", file=sys.stderr)
            out = {
                "format": stats.archive_format,
                "archive_version": stats.archive_version,
                "task_status": stats.task_status,
                "verification_status": stats.verification_status,
                "package_integrity_verified": stats.package_integrity_verified,
                "files": stats.files,
                "directories": stats.directories,
                "bytes": stats.bytes_written,
                "skipped": stats.skipped,
                "failed": stats.failed,
                "warnings": stats.warnings,
                "elapsed_seconds": round(stats.elapsed_seconds, 4),
            }
            if stats.trailer_metadata:
                out["verified_metadata"] = stats.trailer_metadata
            print(json.dumps(out, ensure_ascii=False))
            return 0
    except (YaoError, ValueError, OSError) as exc:
        t_status, v_status, category = _classify_error(exc)
        err_payload: dict[str, object] = {
            "task_status": t_status,
            "verification_status": v_status,
            "error_category": category,
            "error": str(exc),
        }
        if isinstance(exc, RestoreCommitError):
            err_payload["rollback_succeeded"] = exc.rollback_succeeded
            err_payload["rollback_dir"] = str(exc.rollback_dir) if exc.rollback_dir else None
            err_payload["preserved_paths"] = exc.preserved_paths
        print(json.dumps(err_payload, ensure_ascii=False), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
