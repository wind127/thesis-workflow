"""Download only the four public assets. Resume partial ranges and verify before use."""
from hashlib import sha256
from http.client import HTTPException
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent


def digest(path):
    h = sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1<<20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, target, expected):
    if target.is_file():
        if digest(target) != expected:
            raise ValueError("Existing file differs from the public asset")
        return
    tmp = target.with_suffix(target.suffix+".download")
    if tmp.is_symlink():
        raise ValueError("unexpected download path")
    restart = False
    for i in range(6):
        pos = tmp.stat().st_size if not restart and tmp.exists() else 0
        if pos and digest(tmp) == expected:
            tmp.replace(target)
            return
        req = Request(url,headers={"Range":f"bytes={pos}-"} if pos else {})
        try:
            with urlopen(req, timeout=180) as response:
                if response.status == 206 and pos:
                    if not response.headers.get("Content-Range","").startswith(f"bytes {pos}-"):
                        raise ValueError("range mismatch")
                elif response.status == 200:
                    pos = 0
                    restart = False
                else:
                    raise OSError(response.status)
                with tmp.open("ab" if pos else "wb") as f:
                    for data in iter(lambda: response.read(1<<18), b""):
                        f.write(data)
            if digest(tmp) == expected:
                tmp.replace(target)
                return
        except (HTTPException, OSError) as exc:
            if isinstance(exc, HTTPError):
                if exc.fp is not None:
                    exc.close()
                if exc.code == 416 and pos:
                    # Keep the stale partial until a full response is available.
                    restart = True
            if i==5:
                raise
        time.sleep(1+i)
    raise ValueError(f"Download incomplete or changed: {target.name}")


if __name__ == "__main__":
    cache = HERE.parent/"local/vision-cache"
    cache.mkdir(parents=True, exist_ok=True)
    sources = json.loads((HERE/"assets.json").read_text("utf8"))
    for name,(url,expected) in sources.items():
        if Path(name).name != name or not url.startswith("https://"):
            raise ValueError("unexpected manifest")
        fetch(url,cache/name,expected)
        print("verified",name,flush=True)
    (Path(sys.argv[1])/"assets.json").write_text(json.dumps(sources,indent=2)+"\n", encoding="utf8")
