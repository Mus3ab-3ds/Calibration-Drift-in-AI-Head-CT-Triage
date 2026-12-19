"""Real app screenshots for the ISEF deck, demo mode only.

Starts the app (python app/app.py) on 127.0.0.1, drives the installed Edge (headless) through its DevTools
port, and captures at 2x:
  demo        Demo mode tab, saved validation study A (the default study)
  worklist    Worklist tab, sorted by probability, then FIFO view (cached validation studies only)
  lab         Queue lab tab, the saved preregistered setting (nothing is run live)
Each screen is saved twice: deck/assets/raw/<name>.png (as shown, never shared) and deck/assets/<name>.png
with every study ID masked to its last 8 characters. Before a masked picture is saved, the page text and all
input values are searched for a full study ID; if one is found the script stops.
Live mode is never opened. No sealed study can appear: demo mode and the worklist only hold cached validation studies.
Panel positions are written to deck/assets/capture_rects.json so the build can crop panels cleanly.
Run:  python deck/build/capture.py
"""
import base64
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / ".pydeps"), str(ROOT / ".pydeps_video")]

import yaml
from websockets.sync.client import connect

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
C = CFG["deck"]["capture"]
ASSETS = ROOT / CFG["deck"]["dir"] / "assets"
RAW = ASSETS / "raw"
URL = f"http://127.0.0.1:{CFG['demo']['port']}/?__theme=light"
EDGE = next(p for p in CFG["demo"]["screenshot"]["browser_paths"] if Path(p).exists())
KEEP = C["keep_id_chars"]

# A DICOM study UID: digits with at least 5 dots (e.g. 1.2.643.5.1.13...). Masked to "…" + last KEEP characters.
MASK_JS = r"""(()=>{const re=/\d+(?:\.\d+){5,}/g;let n=0;
const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);let t;
while((t=w.nextNode())){if(re.test(t.nodeValue)){re.lastIndex=0;t.nodeValue=t.nodeValue.replace(re,m=>{n++;return '…'+m.slice(-KEEP)})}}
return n})()""".replace("KEEP", str(KEEP))
CHECK_JS = r"""(()=>{const re=/\d+(?:\.\d+){5,}/;const vals=[...document.querySelectorAll('input,textarea')].filter(x=>x.offsetParent).map(x=>x.value);
return re.test(document.body.innerText)||vals.some(v=>re.test(v))})()"""
RECTS_JS = r"""[...document.querySelectorAll('.cd-panel, .cd-panel table, .cd-panel svg, .cd-panel th')].filter(p=>p.offsetParent!==null||p.tagName==='svg')
.map(p=>{const r=p.getBoundingClientRect();
const th=p.tagName==='TH';
return {kind:p.tagName.toLowerCase(),title:th?p.innerText.trim():((p.closest('.cd-panel').querySelector('.cd-bar-title')||{}).innerText||''),x:r.x+scrollX,y:r.y+scrollY,w:r.width,h:r.height}})
.filter(o=>o.kind==='th'||(o.w>200&&o.h>60))"""


class Page:
    """Minimal Chrome DevTools Protocol client (one tab)."""

    def __init__(self, port):
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
        tab = next(t for t in tabs if t["type"] == "page")
        self.ws = connect(tab["webSocketDebuggerUrl"], max_size=2**28)
        self.n = 0

    def cmd(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})

    def js(self, code):
        r = self.cmd("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")

    def wait_for(self, code, timeout=90):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.js(code):
                return
            time.sleep(0.5)
        raise TimeoutError(code)

    def click_text(self, selector, text):
        ok = self.js(f"""(()=>{{const e=[...document.querySelectorAll({json.dumps(selector)})].find(x=>x.offsetParent&&x.innerText.trim().includes({json.dumps(text)}));
                        if(!e)return false;e.click();return true}})()""")
        assert ok, f"not found: {selector} {text}"

    def page_png(self, path):
        h = self.js("document.documentElement.scrollHeight")
        w = self.js("document.documentElement.scrollWidth")
        data = self.cmd("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                        clip={"x": 0, "y": 0, "width": w, "height": h, "scale": 1})["data"]
        path.write_bytes(base64.b64decode(data))


def capture(pg, name, rects):
    """Raw picture, then mask, check, masked picture; store panel positions (CSS px)."""
    pg.js("window.scrollTo(0,0)")
    time.sleep(0.8)
    pg.page_png(RAW / f"{name}.png")
    n = pg.js(MASK_JS)
    if pg.js(CHECK_JS):
        raise SystemExit(f"{name}: a full study ID is still visible after masking; nothing saved")
    time.sleep(0.4)
    pg.page_png(ASSETS / f"{name}.png")
    rects[name] = {"ids_masked": n, "panels": pg.js(RECTS_JS), "scale": C["scale"]}
    print(f"{name}: {n} ID(s) masked")


def main():
    app = subprocess.Popen([sys.executable, str(ROOT / "app" / "app.py")], cwd=ROOT,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    edge = None
    rects = {}
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(URL, timeout=2)
                break
            except Exception:
                time.sleep(1)
        prof = ROOT / CFG["deck"]["dir"] / "build" / "edge_profile"
        edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={prof}",
                                 f"--remote-debugging-port={C['debug_port']}", "--remote-allow-origins=*",
                                 f"--window-size={C['css_width']},{C['css_height']}", URL],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                pg = Page(C["debug_port"])
                break
            except Exception:
                time.sleep(1)
        pg.cmd("Emulation.setDeviceMetricsOverride", width=C["css_width"], height=C["css_height"],
               deviceScaleFactor=C["scale"], mobile=False)
        pg.cmd("Page.enable")
        pg.wait_for("document.querySelector('.cd-tier-word')!==null")
        time.sleep(2)
        label = pg.js("[...document.querySelectorAll('input')].filter(x=>x.offsetParent).map(x=>x.value).join('|')")
        assert C["demo_study_label"] in label, f"demo study is not {C['demo_study_label']}: {label}"

        capture(pg, "demo", rects)
        pg.click_text("button[role=tab]", "Worklist")
        time.sleep(1.5)
        capture(pg, "worklist_sorted", rects)
        pg.click_text("button", "FIFO view")
        time.sleep(1.2)
        capture(pg, "worklist_fifo", rects)
        pg.click_text("button[role=tab]", "Queue lab")
        time.sleep(1.5)
        pg.wait_for("document.body.innerText.includes('Saved project result')")
        capture(pg, "lab", rects)
        (ASSETS / "capture_rects.json").write_text(json.dumps(rects, indent=1), encoding="utf-8")
    finally:
        for proc in (edge, app):
            if proc:
                proc.terminate()
        time.sleep(1)


if __name__ == "__main__":
    main()
