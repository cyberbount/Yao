"""Small repeatable benchmark for the report's performance section.

Usage:
    python benchmark.py --root ./benchmark-data --output-prefix ./benchmark-backup

The script creates three datasets (1 MiB, 10 MiB and 100 MiB by default), then
measures backup and restore wall-clock time. It does not print passwords or
archive contents.
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

from yao.folder_backup import create_folder_backup, restore_folder_backup


def make_dataset(path: Path, size: int) -> None:
    path.mkdir(parents=True, exist_ok=True)
    block = bytes(index % 251 for index in range(1024 * 1024))
    with (path / "payload.bin").open("wb") as handle:
        remaining = size
        while remaining:
            chunk = block[: min(len(block), remaining)]
            handle.write(chunk)
            remaining -= len(chunk)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("benchmark-data"))
    parser.add_argument("--output-prefix", type=Path, default=Path("benchmark-backup"))
    args = parser.parse_args()
    args.root.mkdir(parents=True, exist_ok=False)
    print("size_mib,backup_seconds,restore_seconds,bytes_match")
    for size in (1, 10, 100):
        source = args.root / f"dataset-{size}mb"
        destination = args.root / f"restored-{size}mb"
        archive = args.output_prefix.with_name(f"{args.output_prefix.name}-{size}MiB")
        if archive.exists():
            raise FileExistsError(f"Choose a fresh output prefix: {archive}")
        make_dataset(source, size * 1024 * 1024)
        started = time.perf_counter()
        create_folder_backup(source, archive, "benchmark-fixture-password")
        backup_seconds = time.perf_counter() - started
        started = time.perf_counter()
        restore_folder_backup(archive, destination, "benchmark-fixture-password")
        restore_seconds = time.perf_counter() - started
        with (
            (source / "payload.bin").open("rb") as original,
            (destination / "payload.bin").open("rb") as restored,
        ):
            while True:
                block = original.read(1024 * 1024)
                if restored.read(1024 * 1024) != block:
                    raise AssertionError("Restored bytes do not match source")
                if not block:
                    break
        print(f"{size},{backup_seconds:.4f},{restore_seconds:.4f},true")


if __name__ == "__main__":
    main()
