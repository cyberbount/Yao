"""Cross-platform storage device detection (USB, NVMe SSD, SATA SSD, HDD, partitions)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess  # nosec B404 -- only invokes fixed Windows system PowerShell binary with shell=False.
import tempfile
from pathlib import Path

from .sources import is_wsl

VIRTUAL_FILESYSTEMS: frozenset[str] = frozenset({
    "tmpfs",
    "devtmpfs",
    "proc",
    "sysfs",
    "squashfs",
    "cgroup",
    "cgroup2",
    "overlay",
    "nsfs",
    "tracefs",
    "debugfs",
    "securityfs",
    "pstore",
    "autofs",
    "rpc_pipefs",
    "mqueue",
    "hugetlbfs",
    "configfs",
    "fusectl",
    "binfmt_misc",
    "devpts",
    "efivarfs",
})

_POWERSHELL_CANDIDATES = (
    "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe",
    "powershell.exe",
)

_HOST_VOLUME_SCRIPT = (
    "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
    "$pd = @{}; "
    "Get-PhysicalDisk | ForEach-Object { $pd[[string]$_.DeviceId] = $_ }; "
    "Get-Volume | Where-Object { $_.DriveLetter -and $_.Size -gt 0 } | ForEach-Object { "
    "$dl = [string]$_.DriveLetter; "
    "$part = Get-Partition -DriveLetter $dl -ErrorAction SilentlyContinue | Select-Object -First 1; "
    "$d = if ($part) { $pd[[string]$part.DiskNumber] } else { $null }; "
    "[PSCustomObject]@{ "
    "Letter=$dl; "
    "Label=[string]$_.FileSystemLabel; "
    "DriveType=[string]$_.DriveType; "
    "Total=[int64]$_.Size; "
    "Free=[int64]$_.SizeRemaining; "
    "Bus=if($d){[string]$d.BusType}else{''}; "
    "Media=if($d){[string]$d.MediaType}else{''}; "
    "Model=if($d -and $d.FriendlyName){[string]$d.FriendlyName.Trim()}else{''} "
    "} } | ConvertTo-Json -Compress"
)


def classify_storage_kind(
    *,
    bus: str = "",
    media: str = "",
    model: str = "",
    drive_type: str = "",
    removable: bool = False,
    device_name: str = "",
    rotational: bool | None = None,
) -> str:
    """Classify a volume into USB, NVMe SSD, SSD, HDD, Removable, or System."""
    bus_low = bus.strip().lower()
    media_low = media.strip().lower()
    model_low = model.strip().lower()
    dev_low = device_name.strip().lower()
    dt_low = drive_type.strip().lower()

    if "usb" in bus_low or "usb" in dev_low:
        return "USB"
    if "nvme" in bus_low or "nvme" in dev_low or "nvme" in model_low:
        return "NVMe SSD"
    if "virtual" in model_low:
        return "Linux / WSL"
    if "ssd" in media_low or "ssd" in model_low or rotational is False:
        return "SSD"
    if "hdd" in media_low or rotational is True:
        return "HDD"
    if removable or dt_low == "removable":
        return "USB / Thiết bị rời"
    if "sd" in bus_low or "mmc" in bus_low or "mmcblk" in dev_low:
        return "Thẻ nhớ / Thiết bị rời"
    if bus_low in {"sata", "ata", "sas", "raid", "scsi"}:
        return "Ổ đĩa gắn trong"
    return "Phân vùng hệ thống"


def _read_sysfs_block_info(dev_source: str) -> dict:
    """Inspect /sys/block metadata for a Linux /dev/<part> path."""
    info = {
        "bus": "",
        "media": "",
        "model": "",
        "removable": False,
        "rotational": None,
        "device_name": "",
    }
    if not dev_source.startswith("/dev/"):
        return info
    part_name = Path(dev_source).name
    info["device_name"] = part_name
    block_root = Path("/sys/block")
    if not block_root.is_dir():
        return info

    base_dev = None
    for candidate in block_root.iterdir():
        if part_name == candidate.name or (candidate / part_name).exists():
            base_dev = candidate
            break
    if base_dev is None:
        return info

    try:
        target = os.readlink(base_dev)
        if "/usb" in target.lower():
            info["bus"] = "USB"
        elif base_dev.name.startswith("nvme"):
            info["bus"] = "NVMe"
        elif base_dev.name.startswith("mmcblk"):
            info["bus"] = "MMC"
    except OSError:
        target = ""

    try:
        rem = (base_dev / "removable").read_text(encoding="utf-8").strip()
        info["removable"] = rem == "1"
    except OSError:
        info["removable"] = False

    try:
        rot = (base_dev / "queue" / "rotational").read_text(encoding="utf-8").strip()
        if rot in {"0", "1"}:
            info["rotational"] = rot == "1"
    except OSError:
        info["rotational"] = None

    try:
        model = (base_dev / "device" / "model").read_text(encoding="utf-8", errors="ignore").strip()
        info["model"] = model
    except OSError:
        info["model"] = ""

    return info


def _find_powershell() -> str:
    if os.name == "nt":
        sys_root = Path(os.environ.get("SystemRoot") or r"C:\Windows")
        native_ps = (
            sys_root / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        )
        if native_ps.is_file():
            return str(native_ps)
    for cand in _POWERSHELL_CANDIDATES:
        if os.path.isabs(cand):
            if Path(cand).is_file():
                return cand
        else:
            found = shutil.which(cand)
            if found:
                return found
    return ""


def query_windows_volumes(timeout_sec: float = 5.0) -> list[dict]:
    """Query physical/logical drives (USB, NVMe SSD, SATA SSD, HDD) from Windows PowerShell."""
    ps_exe = _find_powershell()
    if not ps_exe:
        return []
    run_kwargs: dict = {
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "shell": False,
        "timeout": timeout_sec,
        "check": False,
    }
    if os.name == "nt":
        run_kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        completed = subprocess.run(  # nosec B603 -- fixed system binary and fixed PowerShell command, shell=False.
            [ps_exe, "-NoProfile", "-NonInteractive", "-Command", _HOST_VOLUME_SCRIPT],
            **run_kwargs,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    raw = (completed.stdout or "").strip()
    if completed.returncode != 0 or not raw:
        return []
    try:
        parsed = json.loads(raw)
    except ValueError:
        return []
    rows = parsed if isinstance(parsed, list) else [parsed]
    result = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        letter = str(row.get("Letter") or "").strip().upper()
        total = int(row.get("Total") or 0)
        free = int(row.get("Free") or 0)
        if not letter or total <= 0:
            continue
        bus = str(row.get("Bus") or "").strip()
        media = str(row.get("Media") or "").strip()
        model = str(row.get("Model") or "").strip()
        drive_type = str(row.get("DriveType") or "").strip()
        label = str(row.get("Label") or "").strip()
        removable = bus.lower() == "usb" or drive_type.lower() == "removable"
        kind = classify_storage_kind(
            bus=bus,
            media=media,
            model=model,
            drive_type=drive_type,
            removable=removable,
        )
        result.append(
            {
                "letter": letter,
                "host_path": f"{letter}:\\",
                "label": label,
                "model": model,
                "bus": bus or drive_type,
                "kind": kind,
                "removable": removable,
                "total": total,
                "free": free,
            }
        )
    return result


def _mounted_posix_entries() -> dict[str, dict]:
    """Return currently mounted POSIX filesystems without blocking on virtual/Docker mounts."""
    result: dict[str, dict] = {}
    temp_prefix = tempfile.gettempdir().rstrip("/") + "/"
    skip_prefixes = (
        "/usr/",
        "/sys/",
        "/proc/",
        "/dev/",
        "/Docker/",
        "/mnt/wsl",
        "/snap/",
        temp_prefix,
    )
    mount_sources: dict[str, tuple[str, str]] = {}
    mounts = Path("/proc/mounts")
    if mounts.is_file():
        for line in mounts.read_text(encoding="utf-8", errors="replace").splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            source = parts[0]
            mount_point = parts[1].replace("\\040", " ")
            fs_type = parts[2]
            if fs_type in VIRTUAL_FILESYSTEMS:
                continue
            mount_sources[mount_point] = (source, fs_type)
    else:
        mount_sources["/"] = ("", "")

    root_dev = Path("/").stat().st_dev
    for letter in "abcdefghijklmnopqrstuvwxyz":
        drive = Path("/mnt") / letter
        path_str = str(drive)
        if path_str in mount_sources:
            continue
        try:
            if drive.is_dir() and drive.stat().st_dev != root_dev:
                mount_sources[path_str] = (f"{letter.upper()}:\\", "drvfs")
        except OSError:
            continue

    for path_str, (source, fs_type) in mount_sources.items():
        if path_str.startswith(skip_prefixes):
            continue
        if path_str.startswith("/run/") and not path_str.startswith("/run/media/"):
            continue
        try:
            if not Path(path_str).is_dir():
                continue
            usage = shutil.disk_usage(path_str)
        except OSError:
            continue
        if usage.total <= 0:
            continue

        sys_info = _read_sysfs_block_info(source)
        is_drvfs = fs_type == "9p" and path_str.startswith("/mnt/")
        kind = classify_storage_kind(
            bus=sys_info["bus"] or ("Windows" if is_drvfs else ""),
            media=sys_info["media"],
            model=sys_info["model"],
            removable=sys_info["removable"] or path_str.startswith(("/media/", "/run/media/")),
            device_name=sys_info["device_name"],
            rotational=sys_info["rotational"],
        )
        if path_str == "/" and kind == "Phân vùng hệ thống":
            kind = "Linux / Root"
        elif is_drvfs and kind == "Phân vùng hệ thống":
            kind = "Ổ đĩa Windows"

        result[path_str] = {
            "path": path_str,
            "host_path": source.rstrip("\\/") + "\\" if is_drvfs and len(path_str) == 6 else path_str,
            "label": path_str,
            "volume_label": "",
            "model": sys_info["model"],
            "bus": sys_info["bus"] or fs_type,
            "kind": kind,
            "removable": sys_info["removable"] or path_str.startswith(("/media/", "/run/media/")),
            "mounted": True,
            "needs_mount": False,
            "mount_hint": "",
            "total": usage.total,
            "free": usage.free,
        }
    return result


def scan_storage_devices(*, include_host: bool = False) -> list[dict]:
    """Scan local mounted volumes and, when include_host=True on WSL/Windows, full physical disks."""
    if os.name == "posix":
        devices = _mounted_posix_entries()
        if include_host and is_wsl():
            for win in query_windows_volumes():
                letter = win["letter"].lower()
                wsl_path = f"/mnt/{letter}"
                existing = devices.get(wsl_path)
                display_name = " · ".join(
                    p for p in (win["model"], win["label"]) if p
                )
                if existing is not None:
                    existing["host_path"] = win["host_path"]
                    existing["kind"] = win["kind"]
                    existing["bus"] = win["bus"]
                    existing["model"] = win["model"]
                    existing["volume_label"] = win["label"]
                    existing["removable"] = win["removable"]
                    if display_name:
                        existing["label"] = f"{wsl_path} ({display_name})"
                else:
                    devices[wsl_path] = {
                        "path": wsl_path,
                        "host_path": win["host_path"],
                        "label": display_name or win["host_path"],
                        "volume_label": win["label"],
                        "model": win["model"],
                        "bus": win["bus"],
                        "kind": win["kind"],
                        "removable": win["removable"],
                        "mounted": False,
                        "needs_mount": True,
                        "mount_hint": f"sudo mkdir -p {wsl_path} && sudo mount -t drvfs {win['letter']}: {wsl_path}",
                        "total": win["total"],
                        "free": win["free"],
                    }
        return [devices[k] for k in sorted(devices)]

    # Windows native fallback (when not using Qt QStorageInfo)
    devices: dict[str, dict] = {}
    if include_host:
        for win in query_windows_volumes():
            host_path = win["host_path"]
            devices[host_path] = {
                "path": host_path,
                "host_path": host_path,
                "label": " · ".join(p for p in (win["model"], win["label"]) if p) or host_path,
                "volume_label": win["label"],
                "model": win["model"],
                "bus": win["bus"],
                "kind": win["kind"],
                "removable": win["removable"],
                "mounted": True,
                "needs_mount": False,
                "mount_hint": "",
                "total": win["total"],
                "free": win["free"],
            }
    return [devices[k] for k in sorted(devices)]
