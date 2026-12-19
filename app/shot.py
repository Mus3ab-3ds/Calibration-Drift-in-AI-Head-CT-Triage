"""Shared helper for the card pictures: photograph an HTML page with the local Edge browser, then crop.

Headless Edge, a local file, no internet. Crop: just below the footer strip, found by its start colour.
"""
import subprocess
import time
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from app import C, CFG, D, G

S = D["screenshot"]


def hex_rgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)])


def photograph(page_html, out_path, width):
    browser = next((p for p in S["browser_paths"] if Path(p).exists()), None)
    if browser is None:
        raise SystemExit("STOP: no Edge or Chrome found at the paths in config.yaml (demo.screenshot.browser_paths)")
    # Edge can keep its profile lock for a moment after exiting, so cleanup errors are ignored.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        src, raw = Path(tmp) / "page.html", Path(tmp) / "raw.png"
        src.write_text(page_html, encoding="utf-8")
        args = [browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--disable-extensions",
                f"--user-data-dir={tmp}/profile", f"--window-size={width},{S['height']}", f"--screenshot={raw}", src.as_uri()]
        for _ in range(S["attempts"]):
            subprocess.run(args, timeout=S["timeout_s"], capture_output=True)
            # Edge can return at once and write the file a few seconds later: wait until it exists and stops growing.
            deadline, last = time.time() + S["timeout_s"], -1
            while time.time() < deadline:
                size = raw.stat().st_size if raw.exists() else -1
                if size > 0 and size == last:
                    break
                last = size
                time.sleep(S["poll_s"])
            if raw.exists() and raw.stat().st_size:
                break
        else:
            raise SystemExit("STOP: Edge did not write the screenshot")
        img = Image.open(raw).convert("RGB")
        img.load()
    # The footer strip starts with this exact colour at its left edge; cut a margin below its last row.
    footer_start = hex_rgb(C[G["gradients"]["footer"]["stops"][0]])
    a = np.asarray(img).astype(int)
    rows = np.flatnonzero((np.abs(a - footer_start).max(axis=2) <= S["crop_tolerance"]).any(axis=1))
    if len(rows) == 0:
        raise SystemExit("STOP: footer strip not found in the picture; is the window tall enough? (demo.screenshot.height)")
    bottom = min(img.height, rows[-1] + 1 + S["crop_margin_px"])
    img.crop((0, 0, img.width, bottom)).save(out_path)
    return img.width, bottom


ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / CFG["paths"]["results"]
