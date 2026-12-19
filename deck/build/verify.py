"""Checks for deck/index.html in headless Edge (DevTools protocol). Nothing leaves the laptop.

  python deck/build/verify.py shots       screenshot every slide (final state) at 1920x1080 and 1280x720 + layout checks
  python deck/build/verify.py anim        play every slide's animation, wait, compare with the final state (pixel diff);
                                          also the reduced-motion view and the speaker-notes toggle
  python deck/build/verify.py offline     load with the network blocked; list every request and any console error
  python deck/build/verify.py pdf         print to deck/deck.pdf (one page per slide, final state)
Output pictures go to deck/build/shots/. A JSON summary is printed.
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
from PIL import Image, ImageChops
from websockets.sync.client import connect

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
K = CFG["deck"]
HTML = (ROOT / K["out_html"]).resolve().as_uri()
EDGE = next(p for p in CFG["demo"]["screenshot"]["browser_paths"] if Path(p).exists())
SHOTS = ROOT / K["dir"] / "build" / "shots"
SHOTS.mkdir(parents=True, exist_ok=True)
PORT = K["capture"]["debug_port"] + 1
SIZES = [(1920, 1080), (1280, 720)]

LAYOUT_JS = r"""(()=>{
const s=document.querySelector('.slide.active'), R=s.getBoundingClientRect(), k=1920/R.width, out=[];
const leaf=[...s.querySelectorAll('*')].filter(e=>{const cs=getComputedStyle(e);
  if(cs.display==='none'||cs.visibility==='hidden') return false;
  for(let a=e;a&&a!==s;a=a.parentElement){if(parseFloat(getComputedStyle(a).opacity)<0.05) return false;}   // invisible in the final state (crossfade)
  return [...e.childNodes].some(n=>n.nodeType===3&&n.nodeValue.trim().length>0)});
let minFont=999, minEl='';
const boxes=[];
for(const e of leaf){
  const r=e.getBoundingClientRect(); if(!r.width) continue;
  const inSvg=!!e.closest('svg');
  let fs=parseFloat(getComputedStyle(e).fontSize);
  if(inSvg){const svg=e.closest('svg'), vb=svg.viewBox.baseVal; fs=fs*(svg.getBoundingClientRect().width/vb.width)*k;}
  const glyph=/^[\u2190-\u27BF\u25A0-\u25FF!]$/.test(e.textContent.trim());   // tier marks and symbols are shapes, not text
  if(!glyph && fs<minFont){minFont=fs;minEl=e.textContent.trim().slice(0,50);}
  if(r.left<R.left-1||r.right>R.right+1||r.top<R.top-1||r.bottom>R.bottom+1) out.push('outside slide: '+e.textContent.trim().slice(0,60));
  if(!inSvg && (e.scrollWidth>e.clientWidth+2 && getComputedStyle(e).overflow!=='visible')) out.push('clipped: '+e.textContent.trim().slice(0,60));
  boxes.push({e,r,t:e.textContent.trim().slice(0,40)});
}
for(let i=0;i<boxes.length;i++)for(let j=i+1;j<boxes.length;j++){
  const a=boxes[i],b=boxes[j]; if(a.e.contains(b.e)||b.e.contains(a.e)) continue;
  const ox=Math.min(a.r.right,b.r.right)-Math.max(a.r.left,b.r.left), oy=Math.min(a.r.bottom,b.r.bottom)-Math.max(a.r.top,b.r.top);
  if(ox>3&&oy>3) out.push('overlap: "'+a.t+'" / "'+b.t+'"');
}
// cards and panels must not run past the footer or the slide edge
const foot=s.querySelector('.foot'); const F=foot?foot.getBoundingClientRect().top:R.bottom;
for(const c of s.querySelectorAll('.card,.ps,.tile,.shot,.note,.pipe,.splitwrap,.fgrid,.frow,.endrow,.tagrow')){const r=c.getBoundingClientRect();
  if(!foot) break; if(c.closest('.foot')) continue;
  if(r.bottom>F+1) out.push('runs into footer: '+(c.className)+' '+c.textContent.trim().slice(0,40));
  if(r.right>R.right-40||r.left<R.left+40) out.push('near edge: '+c.className);}
return {issues:out, minFont:Math.round(minFont*10)/10, minEl};
})()"""


class Page:
    def __init__(self, port):
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json"))
        tab = next(t for t in tabs if t["type"] == "page")
        self.ws = connect(tab["webSocketDebuggerUrl"], max_size=2**28)
        self.n, self.events = 0, []

    def cmd(self, method, **params):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self.n:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def js(self, code):
        r = self.cmd("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
        return r.get("result", {}).get("value")

    def shot(self, path):
        data = self.cmd("Page.captureScreenshot", format="png")["data"]
        Path(path).write_bytes(base64.b64decode(data))

    def goto(self, url, wait=2.0):
        self.cmd("Page.navigate", url=url)
        time.sleep(wait)


def start():
    prof = ROOT / K["dir"] / "build" / "edge_profile_verify"
    edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={prof}",
                             f"--remote-debugging-port={PORT}", "--remote-allow-origins=*", "--window-size=1920,1080",
                             "--allow-file-access-from-files", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            pg = Page(PORT)
            break
        except Exception:
            time.sleep(0.5)
    pg.cmd("Page.enable")
    pg.cmd("Runtime.enable")
    return edge, pg


def size(pg, w, h, reduce=False):
    pg.cmd("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
    pg.cmd("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce" if reduce else "no-preference"}])


def shots(pg):
    rep = {}
    total = None
    for w, h in SIZES:
        size(pg, w, h)
        pg.goto(HTML + "?static#1")
        total = pg.js("deck.count")
        for i in range(total):
            pg.js(f"deck.show({i})")
            time.sleep(0.6)
            pg.shot(SHOTS / f"final_{w}_{i + 1}.png")
            rep[f"{w}x{h} slide {i + 1}"] = pg.js(LAYOUT_JS)
    return rep


def anim(pg):
    """Play each slide with motion, wait for every animation to end, then compare with the static final picture."""
    rep = {}
    size(pg, 1920, 1080)
    pg.goto(HTML + "?static#1")
    total = pg.js("deck.count")
    for i in range(total):
        pg.js(f"deck.show({i})")
        time.sleep(0.6)
        pg.shot(SHOTS / f"ref_{i + 1}.png")
    pg.goto(HTML + "?noloop#1")
    for i in range(total):
        pg.js(f"deck.show({i})")
        time.sleep(0.25)
        pg.shot(SHOTS / f"mid_{i + 1}.png")              # early frame: proves something was still moving
        ended = pg.js("""new Promise(r=>{const t0=performance.now();(function w(){const a=document.getAnimations().filter(x=>x.playState==='running');
              if(!a.length||performance.now()-t0>9000) r({running:a.length, ms:Math.round(performance.now()-t0)}); else setTimeout(w,100)})()})""")
        time.sleep(1.8)                                    # count-up tiles use requestAnimationFrame, not CSS
        pg.shot(SHOTS / f"end_{i + 1}.png")
        a, b, m = (Image.open(SHOTS / f"{x}_{i + 1}.png").convert("RGB") for x in ("ref", "end", "mid"))
        diff = ImageChops.difference(a, b).getbbox()
        moved = ImageChops.difference(a, m).getbbox() is not None
        rep[f"slide {i + 1}"] = {"animations_left": ended["running"], "settle_ms": ended["ms"], "final_equals_static": diff is None,
                                 "diff_box": diff, "was_animating_at_250ms": moved}
    # reduced motion: no transitions should run at all
    size(pg, 1920, 1080, reduce=True)
    pg.goto(HTML + "?noloop&rm=1#1")
    rm = {}
    for i in range(total):
        pg.js(f"deck.show({i})")
        time.sleep(0.15)
        pg.shot(SHOTS / f"rm_{i + 1}.png")
        running = pg.js("document.getAnimations().filter(x=>x.playState==='running').length")
        d = ImageChops.difference(Image.open(SHOTS / f"ref_{i + 1}.png").convert("RGB"), Image.open(SHOTS / f"rm_{i + 1}.png").convert("RGB")).getbbox()
        rm[f"slide {i + 1}"] = {"running_animations": running, "equals_final_after_150ms": d is None, "diff_box": d}
    rep["reduced_motion"] = rm
    # keys: N toggles notes, arrows move
    size(pg, 1920, 1080)
    pg.goto(HTML + "?static#1")
    pg.cmd("Input.dispatchKeyEvent", type="keyDown", key="n", code="KeyN", text="n")
    notes_on = pg.js("document.getElementById('notes').classList.contains('on') && document.getElementById('notes').innerText.length")
    pg.shot(SHOTS / "notes_on.png")
    pg.cmd("Input.dispatchKeyEvent", type="keyDown", key="ArrowRight", code="ArrowRight", windowsVirtualKeyCode=39)
    time.sleep(0.3)
    after_right = pg.js("deck.cur")
    pg.cmd("Input.dispatchKeyEvent", type="keyDown", key="ArrowLeft", code="ArrowLeft", windowsVirtualKeyCode=37)
    time.sleep(0.3)
    rep["keys"] = {"notes_chars_shown": notes_on, "after_right": after_right, "after_left": pg.js("deck.cur")}
    return rep


def offline(pg):
    pg.cmd("Network.enable")
    pg.cmd("Network.emulateNetworkConditions", offline=True, latency=0, downloadThroughput=-1, uploadThroughput=-1)
    pg.cmd("Log.enable")
    pg.events.clear()
    size(pg, 1920, 1080)
    pg.goto(HTML + "?static#1", wait=3)
    total = pg.js("deck.count")
    for i in range(total):
        pg.js(f"deck.show({i})")
        time.sleep(0.4)
        pg.shot(SHOTS / f"offline_{i + 1}.png")
    pg.js("1")
    reqs = [e["params"]["request"]["url"][:80] for e in pg.events if e.get("method") == "Network.requestWillBeSent"]
    fails = [e["params"].get("errorText") for e in pg.events if e.get("method") == "Network.loadingFailed"]
    errs = [e["params"] for e in pg.events if e.get("method") in ("Runtime.exceptionThrown",)]
    logs = [e["params"]["entry"]["text"][:120] for e in pg.events if e.get("method") == "Log.entryAdded" and e["params"]["entry"]["level"] == "error"]
    fonts = pg.js("[...document.fonts].map(f=>f.family+':'+f.status)")
    imgs = pg.js("[...document.images].map(i=>i.complete&&i.naturalWidth>0)")
    same = all(ImageChops.difference(Image.open(SHOTS / f"offline_{i + 1}.png").convert("RGB"),
                                     Image.open(SHOTS / f"final_1920_{i + 1}.png").convert("RGB")).getbbox() is None for i in range(total))
    return {"requests": reqs, "failed": fails, "exceptions": len(errs), "console_errors": logs, "fonts": fonts,
            "images_loaded": f"{sum(imgs)}/{len(imgs)}", "identical_to_online_shots": same}


def pdf(pg):
    size(pg, 1920, 1080)
    pg.goto(HTML + "?static#1", wait=2)
    pg.js("document.fonts.ready.then(()=>1)")
    data = pg.cmd("Page.printToPDF", printBackground=True, preferCSSPageSize=True, marginTop=0, marginBottom=0,
                  marginLeft=0, marginRight=0)["data"]
    out = ROOT / K["out_pdf"]
    out.write_bytes(base64.b64decode(data))
    return {"pdf": str(out), "bytes": out.stat().st_size}


if __name__ == "__main__":
    mode = sys.argv[1]
    edge, pg = start()
    try:
        res = {"shots": shots, "anim": anim, "offline": offline, "pdf": pdf}[mode](pg)
        print(json.dumps(res, indent=1, default=str))
    finally:
        edge.terminate()
