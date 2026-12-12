"""Replay the frozen and revised gates in isolated temporary roots."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
import holdout

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path, nargs="?", default=ROOT/"vision/showcase")
    args = p.parse_args()
    for name, script in [("before",HERE/"frozen_audit.py"), ("after",ROOT/"vision/audit.py")]:
        print("Replaying", name, flush=True)
        with tempfile.TemporaryDirectory(prefix="thesis-review-") as tmp:
            folder = Path(tmp)
            (folder / "vision").mkdir()
            shutil.copyfile(script,folder/"vision/audit.py")
            check = holdout.run(folder,args.directory.resolve())
        saved = json.loads((HERE/(name+".json")).read_text("utf8"))
        for field in ("protocol","suite_sha256","audit_sha256","cases","pass","reject","invalid"):
            if saved[field] != check[field]:
                raise SystemExit(f"{name}: observed outcome differs ({field})")
        print(name,check["pass"],check["reject"],"same outcomes as recorded")


if __name__ == "__main__":
    main()
