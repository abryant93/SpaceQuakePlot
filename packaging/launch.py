"""Entry point for the bundled desktop app (used by PyInstaller)."""
import multiprocessing
import sys

if __name__ == "__main__":
    multiprocessing.freeze_support()
    from spacequakeplot.desktop.app import main
    sys.exit(main())
