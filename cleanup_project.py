from pathlib import Path
import argparse
import shutil

ROOT = Path(__file__).resolve().parent

# Only temporary files and cache directories are eligible.
CACHE_DIRS = {
    "__pycache__",
    ".pytest_cache",
    ".ipynb_checkpoints",
}

CACHE_FILES = {
    ".DS_Store",
}

def find_candidates():
    candidates = []

    for path in ROOT.rglob("*"):
        # Never inspect or delete anything inside the virtual environment or Git.
        if ".venv" in path.parts or ".git" in path.parts:
            continue

        if path.is_dir() and path.name in CACHE_DIRS:
            candidates.append(path)
        elif path.is_file() and (
            path.name in CACHE_FILES or path.suffix == ".pyc"
        ):
            candidates.append(path)

    # Avoid listing files nested inside a directory already selected.
    filtered = []
    for path in sorted(candidates, key=lambda p: len(p.parts)):
        if not any(parent in path.parents for parent in filtered):
            filtered.append(path)

    return filtered

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--delete",
        action="store_true",
        help="Actually delete the listed temporary files."
    )
    args = parser.parse_args()

    candidates = find_candidates()

    print("\nPROJECT CLEANUP")
    print("=" * 50)

    if not candidates:
        print("No temporary files found.")
        return

    total_size = 0

    for path in candidates:
        if path.is_file():
            size = path.stat().st_size
        else:
            size = sum(
                item.stat().st_size
                for item in path.rglob("*")
                if item.is_file()
            )

        total_size += size
        print(f"{'[DELETE]' if args.delete else '[CANDIDATE]'} {path.relative_to(ROOT)}")

    print(f"\nPotential space to recover: {total_size / (1024**2):.2f} MB")

    if args.delete:
        for path in candidates:
            if path.is_dir():
                shutil.rmtree(path)
            elif path.exists():
                path.unlink()

        print("\nTemporary files deleted.")
    else:
        print("\nDRY RUN: Nothing was deleted.")
        print("Review the list before running with --delete.")

if __name__ == "__main__":
    main()
