import os
import sys

def get_asset_path(relative_path):
    """Get absolute path to resource, works for dev and for PyInstaller --onefile"""
    if hasattr(sys, '_MEIPASS'):
        base_path = sys._MEIPASS
    else:
        # Base directory relative to this utils.py file
        base_path = os.path.dirname(os.path.abspath(__file__))
    
    return os.path.join(base_path, relative_path)


# Example usage when loading an HTML file or setting template folder:
# html_path = get_asset_path(os.path.join("templates", "index.html"))