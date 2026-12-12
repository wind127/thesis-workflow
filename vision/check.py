"""Audit the main pre-archive bundle and the post hoc analyses separately."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

from audit import audit

ROOT = Path(__file__).resolve().parents[1]


def run(path):
    # A public bundle also carries a byte manifest. Run directories rely on .project.json.
    if path.resolve() == ROOT / "vision/showcase" or (path / "manifest.json").exists():
        manifest = json.loads((path/"manifest.json").read_text("utf8"))
        expected = set("C10.npz C100.npz control.npz detail.json extension.json latex-source.zip main.pdf main.tex metrics.csv preview.png summary.tex training.json".split())
        if set(manifest) != expected or any(hashlib.sha256((path/name).read_bytes()).hexdigest()
                                            != manifest[name] for name in expected):
            raise ValueError("published bundle differs from its manifest")
    audit(path)
    with zipfile.ZipFile(path/"latex-source.zip") as archive:
        if archive.testzip() or len(archive.namelist()) != len(set(archive.namelist())):
            raise ValueError("invalid archive")
        for name in ("main.tex","summary.tex"):
            # A Windows checkout may use different line endings.
            if (archive.read(name).decode().splitlines() !=
                    (path/name).read_text("utf8").splitlines()):
                raise ValueError("source and bundle disagree")
        for file in sorted((ROOT/"vision/book").glob("*.tex")):
            if archive.read(file.name).decode().splitlines() != file.read_text("utf8").splitlines():
                raise ValueError(f"{file.name} differs from the manuscript")
    subprocess.run([sys.executable,"-X","utf8",str(ROOT/"evaluation/vision/extra.py"),str(path)],
                   check=True)
    print("Main study and supplementary analyses verified.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",type=Path)
    run(parser.parse_args().directory)
