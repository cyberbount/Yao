"""Core benchmark harness for YAF v2 (.yaf) with multi-run statistics and SHA-256 verification."""

from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import shutil
import statistics
import time
import tracemalloc
from datetime import UTC, datetime
from pathlib import Path

from . import __version__ as YAO_VERSION
from .archive import (
    ARCHIVE_EXTENSION,
    ARCHIVE_FORMAT_SHORT,
    create_backup,
    restore_backup,
    verify_archive,
)
from .folder_backup import (
    create_folder_backup,
    restore_folder_backup,
    verify_folder_backup,
)

_FIXTURE_BIN_BLOCK = bytes(index % 251 for index in range(1024 * 1024))
_FIXTURE_TEXT_LINE = b"yao-benchmark,argon2id,hkdf-sha256,aes-256-gcm,yaf-v2\n"
_FIXTURE_TEXT_BLOCK = _FIXTURE_TEXT_LINE * (1024 * 1024 // len(_FIXTURE_TEXT_LINE))


def _write_pattern(path: Path, size: int, *, binary: bool = True) -> None:
    block = _FIXTURE_BIN_BLOCK if binary else _FIXTURE_TEXT_BLOCK
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("wb") as handle:
        remaining = max(0, int(size))
        while remaining:
            chunk = block[: min(len(block), remaining)]
            handle.write(chunk)
            remaining -= len(chunk)


def make_dataset(path: Path, size: int, *, profile: str = "mixed") -> int:
    """Create a deterministic benchmark dataset and return exact logical file bytes."""
    path.mkdir(parents=True, exist_ok=True)
    total = max(0, int(size))
    if profile == "mixed":
        binary_size = total // 2
        text_size = total - binary_size
        _write_pattern(path / "payload.bin", binary_size, binary=True)
        _write_pattern(path / "records.csv", text_size, binary=False)
        return total
    if profile == "single_large":
        _write_pattern(path / "single_blob.bin", total, binary=True)
        return total
    if profile == "many_small":
        count = 400
        each = max(1024, total // count)
        written = 0
        for idx in range(count):
            sub = path / f"bucket_{idx // 50:02d}"
            f_size = (total - written) if idx == count - 1 else min(each, max(0, total - written))
            _write_pattern(sub / f"item_{idx:04d}.dat", f_size, binary=(idx % 2 == 0))
            written += f_size
        return written
    if profile == "deep_tree":
        cur = path
        for depth in range(12):
            cur = cur / f"level_{depth:02d}"
        cur.mkdir(parents=True, exist_ok=True)
        half = total // 2
        _write_pattern(path / "root_index.csv", half, binary=False)
        _write_pattern(cur / "leaf_payload.bin", total - half, binary=True)
        return total
    raise ValueError(f"Unsupported benchmark profile: {profile}")


def _sha256_tree(root: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir():
            digests[f"dir:{rel}"] = ""
        elif p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as f:
                while True:
                    blk = f.read(1024 * 1024)
                    if not blk:
                        break
                    h.update(blk)
            digests[f"file:{rel}"] = h.hexdigest()
    return digests


def _stats_summary(values: list[float]) -> dict[str, float]:
    if not values:
        return {"mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0, "stdev": 0.0}
    return {
        "mean": round(statistics.mean(values), 4),
        "median": round(statistics.median(values), 4),
        "min": round(min(values), 4),
        "max": round(max(values), 4),
        "stdev": round(statistics.stdev(values), 4) if len(values) > 1 else 0.0,
    }


def _archive_disk_bytes(archive: Path) -> int:
    if archive.is_file():
        return archive.stat().st_size
    return sum(p.stat().st_size for p in archive.rglob("*") if p.is_file())


def run_benchmark(
    root: Path,
    output_prefix: Path,
    *,
    sizes: tuple[int, ...] = (1, 10, 50, 100),
    repeats: int = 1,
    profile: str = "mixed",
    container: str = "yaf",
    password: str = "YaoBenchmark!Pass#2026",
) -> list[dict]:
    """Run multi-repeat YAF (or legacy folder) benchmark scenarios cleanly."""
    root.mkdir(parents=True, exist_ok=False)
    iter_count = max(1, int(repeats))
    use_yaf = container.casefold() != "folder"
    results: list[dict] = []

    for size in sizes:
        source = root / f"dataset-{profile}-{size}mb"
        logical_bytes = make_dataset(source, size * 1024 * 1024, profile=profile)
        expected_tree = _sha256_tree(source)

        run_rows: list[dict] = []
        for rep in range(1, iter_count + 1):
            destination = root / f"restored-{profile}-{size}mb-r{rep}"
            suffix = ARCHIVE_EXTENSION if use_yaf else ""
            archive = output_prefix.with_name(
                f"{output_prefix.name}-{profile}-{size}MiB-r{rep}{suffix}"
            )
            if archive.exists():
                raise FileExistsError(f"Choose a fresh output prefix: {archive}")
            archive.parent.mkdir(parents=True, exist_ok=True)

            backup_timings: dict[str, float] = {}
            tracemalloc.start()
            started = time.perf_counter()
            if use_yaf:
                create_backup(source, archive, password, timings=backup_timings)
            else:
                create_folder_backup(source, archive, password, timings=backup_timings)
            backup_seconds = time.perf_counter() - started
            _cur_b, peak_b = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            verify_started = time.perf_counter()
            if use_yaf:
                verify_archive(archive, password)
            else:
                verify_folder_backup(archive, password)
            verify_seconds = time.perf_counter() - verify_started

            restore_timings: dict[str, float] = {}
            tracemalloc.start()
            started = time.perf_counter()
            if use_yaf:
                restore_backup(archive, destination, password, timings=restore_timings)
            else:
                restore_folder_backup(archive, destination, password, timings=restore_timings)
            restore_seconds = time.perf_counter() - started
            _cur_r, peak_r = tracemalloc.get_traced_memory()
            tracemalloc.stop()

            restored_tree = _sha256_tree(destination)
            if restored_tree != expected_tree:
                raise AssertionError(
                    f"SHA-256 tree mismatch after restore for {profile} {size} MiB run {rep}"
                )

            archive_bytes = _archive_disk_bytes(archive)
            raw_mib = logical_bytes / (1024 * 1024)
            run_rows.append(
                {
                    "run": rep,
                    "backup_seconds": round(backup_seconds, 4),
                    "verify_seconds": round(verify_seconds, 4),
                    "restore_seconds": round(restore_seconds, 4),
                    "backup_kdf_seconds": round(backup_timings.get("kdf_seconds", 0.0), 4),
                    "backup_encrypt_io_seconds": round(
                        backup_timings.get("encrypt_io_seconds", 0.0), 4
                    ),
                    "restore_kdf_seconds": round(restore_timings.get("kdf_seconds", 0.0), 4),
                    "restore_decrypt_staging_seconds": round(
                        restore_timings.get("decrypt_staging_seconds", 0.0), 4
                    ),
                    "restore_merge_seconds": round(
                        restore_timings.get("merge_seconds", 0.0), 4
                    ),
                    "backup_mib_per_sec": round(raw_mib / max(backup_seconds, 1e-6), 2),
                    "restore_mib_per_sec": round(raw_mib / max(restore_seconds, 1e-6), 2),
                    "archive_bytes": archive_bytes,
                    "overhead_bytes": archive_bytes - logical_bytes,
                    "backup_peak_py_mib": round(peak_b / (1024 * 1024), 2),
                    "restore_peak_py_mib": round(peak_r / (1024 * 1024), 2),
                    "sha256_match": True,
                }
            )
            shutil.rmtree(destination, ignore_errors=True)
            if archive.is_dir():
                shutil.rmtree(archive, ignore_errors=True)
            elif archive.exists():
                archive.unlink()

        shutil.rmtree(source, ignore_errors=True)

        b_stats = _stats_summary([r["backup_seconds"] for r in run_rows])
        v_stats = _stats_summary([r["verify_seconds"] for r in run_rows])
        r_stats = _stats_summary([r["restore_seconds"] for r in run_rows])
        b_tp = _stats_summary([r["backup_mib_per_sec"] for r in run_rows])
        r_tp = _stats_summary([r["restore_mib_per_sec"] for r in run_rows])
        bkdf = _stats_summary([r["backup_kdf_seconds"] for r in run_rows])
        beio = _stats_summary([r["backup_encrypt_io_seconds"] for r in run_rows])
        rkdf = _stats_summary([r["restore_kdf_seconds"] for r in run_rows])
        rdec = _stats_summary([r["restore_decrypt_staging_seconds"] for r in run_rows])
        rmerge = _stats_summary([r["restore_merge_seconds"] for r in run_rows])

        archive_bytes = run_rows[0]["archive_bytes"]
        overhead_bytes = archive_bytes - logical_bytes
        results.append(
            {
                "container": ARCHIVE_FORMAT_SHORT if use_yaf else "FOLDER",
                "profile": profile,
                "size_mib": size,
                "raw_bytes": logical_bytes,
                "archive_bytes": archive_bytes,
                "overhead_bytes": overhead_bytes,
                "overhead_pct": round(100.0 * overhead_bytes / max(1, logical_bytes), 4),
                "repeats": iter_count,
                "backup_seconds": b_stats["mean"],
                "backup_median_seconds": b_stats["median"],
                "backup_min_seconds": b_stats["min"],
                "backup_max_seconds": b_stats["max"],
                "backup_stddev_seconds": b_stats["stdev"],
                "verify_seconds": v_stats["mean"],
                "verify_median_seconds": v_stats["median"],
                "verify_min_seconds": v_stats["min"],
                "verify_max_seconds": v_stats["max"],
                "verify_stddev_seconds": v_stats["stdev"],
                "restore_seconds": r_stats["mean"],
                "restore_median_seconds": r_stats["median"],
                "restore_min_seconds": r_stats["min"],
                "restore_max_seconds": r_stats["max"],
                "restore_stddev_seconds": r_stats["stdev"],
                "backup_kdf_seconds": bkdf["mean"],
                "backup_encrypt_io_seconds": beio["mean"],
                "restore_kdf_seconds": rkdf["mean"],
                "restore_decrypt_staging_seconds": rdec["mean"],
                "restore_merge_seconds": rmerge["mean"],
                "backup_mib_per_sec": b_tp["mean"],
                "restore_mib_per_sec": r_tp["mean"],
                "peak_py_mib": max(
                    max(r["backup_peak_py_mib"] for r in run_rows),
                    max(r["restore_peak_py_mib"] for r in run_rows),
                ),
                "bytes_match": True,
                "runs": run_rows,
            }
        )
    return results


def save_benchmark_json(rows: list[dict], output_path: Path) -> None:
    """Persist benchmark results and host metadata in JSON format."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "app": f"Yao {YAO_VERSION}",
        "format": "Yao Archive Format (YAF v2, .yaf)",
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "cpus": os.cpu_count() or 1,
        "kdf": "Argon2id (t=3, m=65536 KiB, p=2)",
        "kdf_separation": "HKDF-SHA256 (YAO2-RECORD-AEAD + YAO2-TRAILER-AEAD)",
        "cipher": "AES-256-GCM (chunk 1 MiB + SHA-256 stream trailer)",
        "rows": rows,
    }
    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def save_benchmark_csv(rows: list[dict], output_path: Path) -> None:
    """Persist summary benchmark table to CSV cleanly."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "container",
        "profile",
        "size_mib",
        "repeats",
        "raw_bytes",
        "archive_bytes",
        "overhead_bytes",
        "overhead_pct",
        "backup_seconds",
        "backup_median_seconds",
        "backup_min_seconds",
        "backup_max_seconds",
        "backup_stddev_seconds",
        "verify_seconds",
        "restore_seconds",
        "restore_median_seconds",
        "restore_min_seconds",
        "restore_max_seconds",
        "restore_stddev_seconds",
        "backup_kdf_seconds",
        "backup_encrypt_io_seconds",
        "restore_kdf_seconds",
        "restore_decrypt_staging_seconds",
        "restore_merge_seconds",
        "backup_mib_per_sec",
        "restore_mib_per_sec",
        "peak_py_mib",
        "bytes_match",
    ]
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
