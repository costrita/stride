"""Download the CMU running trials and check their SHA-256 (python -m stride.fetch).

Files go to data/raw/cmu/ (git-ignored, about 3.4 MB). Files already present with the right
checksum are not downloaded again. A checksum mismatch stops the pipeline: the analysis is only
reproducible on exactly these bytes.
"""

import hashlib
import sys
import time
import urllib.request

from . import config as C


def sha256(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files() -> list[tuple[str, str]]:
    """(subject, file name) for every skeleton and motion file the analysis needs."""
    out = []
    for g in C.GROUPS.values():
        s = g["subject"]
        out.append((s, f"{s}.asf"))
        out += [(s, f"{s}_{t}.amc") for t in g["trials"]]
    return list(dict.fromkeys(out))


def main():
    C.RAW_DIR.mkdir(parents=True, exist_ok=True)
    bad = []
    for subject, name in files():
        dest = C.RAW_DIR / name
        if not (dest.exists() and sha256(dest) == C.SHA256[name]):
            url = f"{C.CMU_BASE}/{subject}/{name}"
            req = urllib.request.Request(url, headers={"User-Agent": "stride-fetch/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                dest.write_bytes(r.read())
            time.sleep(0.2)  # be gentle with the CMU server
            print(f"downloaded {name}")
        if sha256(dest) != C.SHA256[name]:
            bad.append(name)
    if bad:
        sys.exit(f"checksum mismatch: {', '.join(bad)}")
    print(f"{len(files())} files in {C.RAW_DIR.relative_to(C.ROOT)}, checksums OK")


if __name__ == "__main__":
    main()
