"""
Library Manager - Dynamic Languages practical project.

Run:   python main.py            (loads library_data.json, or creates sample data)
       python main.py --reset    (start again from the sample data)
"""
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)          # so `python path/to/main.py` works from any folder

from core.storage import load_library, seed_library  # noqa: E402
from gui.app import LibraryApp  # noqa: E402

DATA_PATH = os.path.join(BASE_DIR, "library_data.json")


def main():
    if "--reset" in sys.argv and os.path.exists(DATA_PATH):
        os.remove(DATA_PATH)
    library = load_library(DATA_PATH) or seed_library()
    LibraryApp(library, DATA_PATH).mainloop()


if __name__ == "__main__":
    main()
