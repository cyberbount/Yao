"""PyInstaller launcher for headless yao-cli."""

from yao.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
