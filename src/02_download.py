"""Download files in data/manifest.csv from files.isimip.org into data/isimip/, verifying sha512."""
import hashlib
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "data" / "isimip"
DEST.mkdir(parents=True, exist_ok=True)
man = pd.read_csv(sys.argv[1] if len(sys.argv) > 1 else ROOT / "data" / "manifest.csv")


def sha512(p):
    h = hashlib.sha512()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch(row):
    out = DEST / row.name
    if out.exists() and out.stat().st_size == row.size and sha512(out) == row.sha512:
        return row.name, "cached"
    tmp = out.with_suffix(".part")
    for attempt in range(4):
        try:
            with requests.get(row.url, stream=True, timeout=300) as r:
                r.raise_for_status()
                with open(tmp, "wb") as fh:
                    for chunk in r.iter_content(1 << 20):
                        fh.write(chunk)
            if sha512(tmp) != row.sha512:
                raise IOError("checksum mismatch")
            tmp.rename(out)
            return row.name, "ok"
        except Exception as e:  # noqa
            err = e
    return row.name, f"FAILED: {err}"


rows = list(man.itertuples(index=False))
bad = []
with ThreadPoolExecutor(8) as ex:
    futs = [ex.submit(fetch, r) for r in rows]
    for i, f in enumerate(as_completed(futs), 1):
        name, status = f.result()
        if status.startswith("FAILED"):
            bad.append((name, status))
        if i % 25 == 0 or status.startswith("FAILED"):
            print(f"{i}/{len(rows)} {name} {status}", flush=True)
print("done; failures:", len(bad))
for b in bad:
    print(b)
sys.exit(1 if bad else 0)
