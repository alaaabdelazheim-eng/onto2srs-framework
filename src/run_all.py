from __future__ import annotations

import sys
from pathlib import Path

from .run_pipeline import run


def main(argv):
    base = Path(__file__).resolve().parents[1]
    ds_root = base / "datasets"

    # run all folders that start with "DS"
    folders = sorted([p.name for p in ds_root.iterdir() if p.is_dir() and p.name.startswith("DS")])

    for ds in folders:
        print(f"[batch] Running {ds} ...")
        run(ds)

    print("[batch] All done.")


if __name__ == "__main__":
    main(sys.argv[1:])

