import sys
from pathlib import Path


def get_asset_path(relative_path):
    """Absolute path to a file inside the nerdstalker package, in dev and in a PyInstaller bundle."""
    if hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS) / "nerdstalker"
    else:
        base = Path(__file__).resolve().parent
    return str(base / relative_path)
