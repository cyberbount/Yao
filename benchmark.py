"""Repeatable benchmark CLI wrapper for Yao (delegates core logic to yao.benchmark)."""

from __future__ import annotations

import argparse
from pathlib import Path

from yao.benchmark import (
    make_dataset,
    run_benchmark,
    save_benchmark_csv,
    save_benchmark_json,
)

__all__ = [
    "make_dataset",
    "run_benchmark",
    "save_benchmark_csv",
    "save_benchmark_json",
    "main",
]


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Đo hiệu năng sao lưu / xác thực / khôi phục Yao Archive Format (.yaf)."
    )
    parser.add_argument("--root", type=Path, default=Path("benchmark-data"))
    parser.add_argument("--output-prefix", type=Path, default=Path("benchmark-backup"))
    parser.add_argument(
        "--sizes",
        type=int,
        nargs="+",
        default=[1, 10, 50, 100],
        help="Dataset sizes in MiB (default: 1 10 50 100)",
    )
    parser.add_argument(
        "--repeats",
        type=int,
        default=1,
        help="Number of measured runs per scenario (default: 1; use >=3 for variance stats)",
    )
    parser.add_argument(
        "--profile",
        choices=("mixed", "single_large", "many_small", "deep_tree"),
        default="mixed",
        help="Dataset layout profile (default: mixed)",
    )
    parser.add_argument(
        "--container",
        choices=("yaf", "folder"),
        default="yaf",
        help="Archive container type (default: yaf)",
    )
    parser.add_argument(
        "--json-out",
        type=Path,
        default=None,
        help="Optional path to write structured JSON results",
    )
    parser.add_argument(
        "--csv-out",
        type=Path,
        default=None,
        help="Optional path to write CSV summary table",
    )
    args = parser.parse_args()
    rows = run_benchmark(
        args.root,
        args.output_prefix,
        sizes=tuple(args.sizes),
        repeats=args.repeats,
        profile=args.profile,
        container=args.container,
    )
    if args.json_out is not None:
        save_benchmark_json(rows, args.json_out)
    if args.csv_out is not None:
        save_benchmark_csv(rows, args.csv_out)

    print(
        "profile,size_mib,repeats,backup_seconds,verify_seconds,restore_seconds,"
        "backup_kdf_seconds,backup_encrypt_io_seconds,restore_kdf_seconds,"
        "restore_decrypt_staging_seconds,restore_merge_seconds,"
        "backup_mib_per_sec,restore_mib_per_sec,overhead_bytes,peak_py_mib,bytes_match"
    )
    for r in rows:
        print(
            f"{r['profile']},{r['size_mib']},{r['repeats']},"
            f"{r['backup_seconds']:.4f},{r['verify_seconds']:.4f},{r['restore_seconds']:.4f},"
            f"{r['backup_kdf_seconds']:.4f},{r['backup_encrypt_io_seconds']:.4f},"
            f"{r['restore_kdf_seconds']:.4f},{r['restore_decrypt_staging_seconds']:.4f},"
            f"{r['restore_merge_seconds']:.4f},{r['backup_mib_per_sec']:.2f},"
            f"{r['restore_mib_per_sec']:.2f},{r['overhead_bytes']},{r['peak_py_mib']:.2f},true"
        )


if __name__ == "__main__":
    main()
