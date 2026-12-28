"""Compatibility shim re-exporting docs.reference_yaf_reader."""

from __future__ import annotations

from docs.reference_yaf_reader import (
    ReferenceAuthError,
    ReferenceFormatError,
    main,
    verify_and_extract_yaf,
    verify_and_extract_yao2,
)

__all__ = [
    "ReferenceAuthError",
    "ReferenceFormatError",
    "main",
    "verify_and_extract_yaf",
    "verify_and_extract_yao2",
]

if __name__ == "__main__":
    raise SystemExit(main())
