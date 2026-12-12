"""Rebuild the UnderCover database from data/: uv run -m backend.seed"""

from backend.db import db_path, seed


def main() -> None:
    """Seed the database and print what it holds."""
    counts = seed()
    print(f"Seeded {db_path()}")
    for kind, count in counts.items():
        print(f"  {kind}: {count}")


if __name__ == "__main__":
    main()
