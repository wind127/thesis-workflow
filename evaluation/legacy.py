"""Replay only the three applicable checks at the original pre-manifest boundary."""
import json
from pathlib import Path
import sys
import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[1]


def guard(root, group):
    # Use the actual existing code, not a synthetic always-pass comparator.
    sys.path[:0] = [str(ROOT/"tools"), str(ROOT/"study")]
    try:
        import compose
        from pipeline import check_sources
        from pdf_audit import audit
    finally:
        del sys.path[:2]
    if group == "paper":
        try:
            check_sources(root)
        except ValueError:
            return ["citation_keys"]
    elif group == "numbers":
        def load(name):
            return json.loads((root/name).read_text("utf8"))
        packs = {}
        for dataset in compose.DS:
            with np.load(root/(dataset+".npz"), allow_pickle=False) as src:
                packs[dataset] = dict(src)
        obs = compose.evidence(load("scores.json"), load("extension.json"), load("calibration.json"), packs)
        if obs != json.loads((ROOT/"study/reference.json").read_text("utf8")):
            return ["reference"]
    elif group == "pdf":
        with pymupdf.open(root/"main.pdf") as document:
            report = audit(document, range(1, len(document)+1), 8)
            if report["invalid_internal_bookmarks"] or any(set(r["flags"])-{"small_text"} for r in report["pages"]):
                return ["pdf_audit"]
    else:
        raise ValueError("unknown group")
    return []
