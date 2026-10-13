"""Where the benchmark manual comes from.

The Maruti Suzuki Dzire manual this project was built for is only distributed
through Maruti's app, so it cannot be downloaded by a script. The benchmark
uses the Hyundai Aura (Aug 2023 onward) owner's manual instead: the Dzire's
direct compact-sedan rival, published by Hyundai India at a stable URL. The
PDF is never committed; it is downloaded and checked against its hash.
"""
import hashlib
import os
import urllib.request

MANUAL_URL = ("https://www.hyundai.com/content/dam/hyundai/in/en/data/connect-to-service/"
              "owners-manual/2025/auraaug2023-present.pdf")
MANUAL_SHA256 = "69ce32301c3f2d466a3c9b76fc8cc48052245a5f8e893fd34ef4b89bae5ed0d8"
MANUAL_PATH = os.path.join("data", "hyundai_aura_owners_manual.pdf")


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def ensure_manual(path: str = MANUAL_PATH) -> str:
    """Download the benchmark manual if missing and verify it is the exact file the questions were written on."""
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        req = urllib.request.Request(MANUAL_URL, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
            f.write(r.read())
        os.replace(path + ".part", path)
    digest = sha256(path)
    if digest != MANUAL_SHA256:
        raise RuntimeError(f"{path} has sha256 {digest}, expected {MANUAL_SHA256}: Hyundai may have "
                           "published a new edition, so the gold page numbers in eval/ may not match it.")
    return path
