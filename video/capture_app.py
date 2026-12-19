"""Record the real report-card app for the explainer video.

Starts the app (python app/app.py), opens it in Edge with the remote-debugging port, drives it like a user
(tabs, path box, buttons, sliders) and saves a screenshot after every step into video/frames/app/.
Everything stays on this laptop (127.0.0.1). Only validation studies are scored.
Run:  python video/capture_app.py
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps"), str(ROOT / ".pydeps_video")]

import yaml
from websockets.sync.client import connect

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
V = CFG["video"]
OUT = ROOT / "video" / "frames" / "app"
OUT.mkdir(parents=True, exist_ok=True)
URL = f"http://127.0.0.1:{CFG['demo']['port']}/?__theme=light"
EDGE = next(p for p in CFG["demo"]["screenshot"]["browser_paths"] if Path(p).exists())
STUDY = V["live_study"]


class Page:
    """Minimal Chrome DevTools Protocol client (one tab)."""

    def __init__(self, port):
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
        tab = next(t for t in tabs if t["type"] == "page")
        self.ws = connect(tab["webSocketDebuggerUrl"], max_size=2**27)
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

    def shot(self, name, clip=None):
        p = dict(format="png", captureBeyondViewport=True)
        if clip:
            p["clip"] = {**clip, "scale": 1}
        data = self.cmd("Page.captureScreenshot", **p)["data"]
        import base64
        (OUT / f"{name}.png").write_bytes(base64.b64decode(data))
        print("shot", name)

    def wait_for(self, code, timeout=90):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.js(code):
                return True
            time.sleep(0.5)
        raise TimeoutError(code + " | page says: " + str(self.js("document.body.innerText.slice(0,400)")))

    def click_text(self, selector, text):
        """Click the first visible element matching `selector` whose text contains `text`."""
        ok = self.js(f"""(()=>{{const e=[...document.querySelectorAll({json.dumps(selector)})].find(x=>x.offsetParent&&x.innerText.trim().includes({json.dumps(text)}));
                        if(!e)return false;e.scrollIntoView({{block:'center'}});e.click();return true}})()""")
        assert ok, f"not found: {selector} {text}"

    def set_input(self, selector_idx, value):
        """Type into the n-th visible text or number input with real key events (Gradio only trusts those)."""
        self.js(f"""(()=>{{const e=[...document.querySelectorAll('input[type=number],textarea,input[type=text]')].filter(x=>x.offsetParent)[{selector_idx}];
                    e.focus();e.select()}})()""")
        self.cmd("Input.dispatchKeyEvent", type="keyDown", key="Backspace", code="Backspace", windowsVirtualKeyCode=8)
        self.cmd("Input.dispatchKeyEvent", type="keyUp", key="Backspace", code="Backspace", windowsVirtualKeyCode=8)
        self.cmd("Input.insertText", text=str(value))
        self.cmd("Input.dispatchKeyEvent", type="keyDown", key="Tab", code="Tab", windowsVirtualKeyCode=9)
        self.cmd("Input.dispatchKeyEvent", type="keyUp", key="Tab", code="Tab", windowsVirtualKeyCode=9)


def main():
    app = subprocess.Popen([sys.executable, str(ROOT / "app" / "app.py")], cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    prof = ROOT / "video" / "edge_profile"
    edge = None
    try:
        for _ in range(90):
            try:
                urllib.request.urlopen(URL, timeout=2)
                break
            except Exception:
                time.sleep(1)
        edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={prof}", f"--remote-debugging-port={V['debug_port']}",
                                 "--remote-allow-origins=*", f"--window-size={V['width']},{V['height']}", URL], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            try:
                pg = Page(V["debug_port"])
                break
            except Exception:
                time.sleep(1)
        pg.cmd("Emulation.setDeviceMetricsOverride", width=V["width"], height=V["height"], deviceScaleFactor=1, mobile=False)
        pg.cmd("Page.enable")
        pg.wait_for("document.querySelector('.cd-tier-word')!==null", 90)
        time.sleep(1.5)
        col = pg.js("(()=>{const r=document.querySelector('.gradio-container').getBoundingClientRect();return [r.x,r.width]})()")
        x0, w = max(0, col[0] - 12), col[1] + 24

        def column(name, height=None):
            h = height or pg.js("document.documentElement.scrollHeight")
            pg.shot(name, {"x": x0, "y": 0, "width": w, "height": h})

        # 1 Demo mode: three studies, one per tier (dropdown choices A, D, E in the app)
        pg.js("window.scrollTo(0,0)")
        column("demo_top", 1000)
        pg.js("document.querySelector('.cd-panel:nth-of-type(3)')?.scrollIntoView()")
        column("demo_full")
        # 2 Live mode: a validation study scored from its folder on this laptop
        pg.click_text("button[role=tab]", "Live mode")
        time.sleep(1)
        pg.js("window.scrollTo(0,0)")
        column("live_empty", 1000)
        pg.set_input(0, STUDY)
        time.sleep(0.5)
        column("live_typed", 1000)
        pg.click_text("button", "Score this folder")
        time.sleep(1.5)
        column("live_scoring", 1000)
        pg.wait_for("[...document.querySelectorAll('.cd-tier-word')].some(e=>e.offsetParent)", 120)
        time.sleep(1.5)
        column("live_result")
        pg.click_text("button", "Add scan to queue")
        time.sleep(1.5)
        column("live_added", 1100)
        # 3 Worklist
        pg.click_text("button[role=tab]", "Worklist")
        time.sleep(1.2)
        pg.js("window.scrollTo(0,0)")
        column("worklist_sorted", 1500)
        pg.click_text("button", "FIFO view")
        time.sleep(1)
        column("worklist_fifo", 1500)
        pg.click_text("button", "Sorted by probability")
        time.sleep(1)
        pg.js("(()=>{const r=[...document.querySelectorAll('.wl tr[data-uid]')].find(x=>x.offsetParent&&x.innerText.includes('live'));r&&r.click()})()")
        time.sleep(2)
        column("worklist_card")
        # 4 Queue lab: saved setting, then a new setting run live
        pg.click_text("button[role=tab]", "Queue lab")
        time.sleep(1.2)
        pg.js("window.scrollTo(0,0)")
        column("lab_saved")
        pg.js("document.querySelectorAll('input[type=number]')")
        nums = pg.js("[...document.querySelectorAll('input[type=number]')].filter(x=>x.offsetParent).map(x=>x.getAttribute('aria-label'))")
        print(nums)
        idx = {k: i for i, k in enumerate([n for n in nums if n])}
        pg.set_input(idx[next(k for k in idx if "Bleed rate" in k)], V["lab_bleed_pct"])
        pg.set_input(idx[next(k for k in idx if "Median read" in k)], V["lab_median_min"])
        time.sleep(0.5)
        pg.click_text("button", "Run simulation")
        time.sleep(1.2)
        column("lab_running", 1000)
        pg.wait_for("document.body.innerText.includes('Exploration, not a preregistered result')", 120)
        time.sleep(1.5)
        column("lab_live")
    finally:
        for proc in (edge, app):
            if proc:
                proc.terminate()
        time.sleep(1)


if __name__ == "__main__":
    main()
