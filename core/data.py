"""Data layer: SQLite for structured data, ChromaDB for vector search.

Placeholder only. Implement loaders and queries here.
"""

from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SQLITE_PATH = DATA_DIR / "pathfinder.db"
CHROMA_DIR = DATA_DIR / "chroma"
