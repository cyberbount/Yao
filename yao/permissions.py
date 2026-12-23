"""Device identity, OS read/write permission preflight and approval persistence."""

from __future__ import annotations

import getpass
import os
import platform
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .sources import normalize_user_path
from .state import StateStore


@dataclass(frozen=True)
class PermissionCheck:
    scope: str  # "read" or "write"
    path: str
    ok: bool
    detail: str


@dataclass
class PreflightReport:
    device_id: str
    items: list[PermissionCheck] = field(default_factory=list)

    @property
    def denied(self) -> list[PermissionCheck]:
        return [item for item in self.items if not item.ok]

    @property
    def allowed(self) -> list[PermissionCheck]:
        return [item for item in self.items if item.ok]


def current_device_id() -> str:
    """Return a human-readable identifier for the current device and OS user."""
    host = platform.node() or "local-device"
    system = platform.system() or "OS"
    user = getpass.getuser() or "user"
    return f"{host} ({system} · {user})"


def check_read_access(raw_path: str | Path) -> PermissionCheck:
    """Verify the current OS process can read the file or directory."""
    normalized = normalize_user_path(raw_path)
    target = Path(normalized).expanduser()
    try:
        if target.is_symlink():
            return PermissionCheck(
                "read",
                str(target),
                False,
                "Không hỗ trợ liên kết tượng trưng (symlink); hãy chọn đường dẫn thật.",
            )
        if not target.exists():
            return PermissionCheck("read", str(target), False, "Đường dẫn không tồn tại.")
        resolved = target.resolve()
        if resolved.is_dir():
            if not os.access(resolved, os.R_OK | os.X_OK):
                return PermissionCheck(
                    "read", str(resolved), False, "Thiếu quyền đọc/mở thư mục trên hệ điều hành."
                )
            with os.scandir(resolved) as entries:
                next(entries, None)
            return PermissionCheck("read", str(resolved), True, "Đọc thư mục hợp lệ.")
        if resolved.is_file():
            with resolved.open("rb") as handle:
                handle.read(0)
            return PermissionCheck("read", str(resolved), True, "Đọc tệp hợp lệ.")
        return PermissionCheck(
            "read", str(resolved), False, "Không phải tệp hoặc thư mục thông thường."
        )
    except PermissionError:
        return PermissionCheck(
            "read", str(target), False, "Hệ điều hành từ chối quyền đọc (PermissionError)."
        )
    except OSError as exc:
        return PermissionCheck("read", str(target), False, f"Không thể truy cập: {exc}")


def check_write_access(raw_path: str | Path) -> PermissionCheck:
    """Verify the current OS process can write inside the destination or its nearest parent."""
    normalized = normalize_user_path(raw_path)
    target = Path(normalized).expanduser().absolute()
    probe_dir = target
    while not probe_dir.exists():
        parent = probe_dir.parent
        if parent == probe_dir:
            break
        probe_dir = parent
    if not probe_dir.exists() or not probe_dir.is_dir():
        return PermissionCheck(
            "write",
            str(target),
            False,
            f"Không tìm thấy thư mục cha hợp lệ để ghi: {probe_dir}",
        )
    try:
        if not os.access(probe_dir, os.W_OK | os.X_OK):
            return PermissionCheck(
                "write",
                str(target),
                False,
                f"Thiếu quyền ghi vào {probe_dir} trên hệ điều hành.",
            )
        with tempfile.NamedTemporaryFile(
            dir=probe_dir, prefix=".yao-perm-", delete=True
        ):
            pass
        return PermissionCheck("write", str(target), True, "Quyền ghi hợp lệ.")
    except PermissionError:
        return PermissionCheck(
            "write",
            str(target),
            False,
            f"Hệ điều hành từ chối quyền ghi tại {probe_dir} (PermissionError).",
        )
    except OSError as exc:
        return PermissionCheck("write", str(target), False, f"Không thể ghi: {exc}")


def preflight_permissions(
    mode: str,
    sources: Sequence[str | Path] = (),
    destination: str | Path = "",
) -> PreflightReport:
    """Run read/write OS permission checks for scan, backup or restore."""
    report = PreflightReport(device_id=current_device_id())
    seen: set[tuple[str, str]] = set()
    for src in sources:
        check = check_read_access(src)
        key = (check.scope, check.path)
        if key not in seen:
            seen.add(key)
            report.items.append(check)
    if mode in {"backup", "restore"} and str(destination).strip():
        check = check_write_access(destination)
        key = (check.scope, check.path)
        if key not in seen:
            seen.add(key)
            report.items.append(check)
    return report


def _is_path_covered(granted_path: str, requested_path: str) -> bool:
    try:
        granted = Path(granted_path)
        requested = Path(requested_path)
    except OSError:
        return granted_path == requested_path
    return requested == granted or requested.is_relative_to(granted)


def missing_device_grants(
    store: StateStore, username: str, device_id: str, report: PreflightReport
) -> list[PermissionCheck]:
    """Return allowed checks that have not yet been approved by the user on this device."""
    existing = store.list_device_permissions(username, device_id)
    missing: list[PermissionCheck] = []
    for item in report.allowed:
        covered = any(
            row["scope"] == item.scope and _is_path_covered(row["path"], item.path)
            for row in existing
        )
        if not covered:
            missing.append(item)
    return missing
