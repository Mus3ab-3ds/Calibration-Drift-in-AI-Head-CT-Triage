"""Fallback deck: deck/deck.pptx. One full-slide picture per slide (the final state of the HTML deck, 1920x1080),
speaker notes from the HTML notes, a fade transition between slides, alt text on every picture.
Slides are pictures, so text in the .pptx is not editable; the HTML deck is the primary deliverable."""
import re, html, sys, yaml
from pathlib import Path
from pptx import Presentation
from pptx.util import Emu
from lxml import etree
ROOT = Path(__file__).resolve().parents[2]
CFG = yaml.safe_load(open(ROOT / "config.yaml", encoding="utf-8"))
K = CFG["deck"]
doc = re.sub(r"data:[a-z/+\-]+;base64,[A-Za-z0-9+/=]+", "", (ROOT / K["out_html"]).read_text(encoding="utf-8"))
notes = [html.unescape(n) for n in re.findall(r'data-notes="([^"]*)"', doc)]
titles = [html.unescape(re.sub(r"<[^>]+>", "", t)).strip() for t in re.findall(r"<h1[^>]*>(.*?)</h1>|<h2[^>]*>(.*?)</h2>", doc, flags=re.S) for t in t if t]
shots = sorted((ROOT / "deck" / "build" / "shots").glob("final_1920_*.png"), key=lambda p: int(p.stem.split("_")[-1]))
assert len(shots) == len(notes) == 9, (len(shots), len(notes))
prs = Presentation()
prs.slide_width, prs.slide_height = Emu(12192000), Emu(6858000)      # 16:9, 13.333 x 7.5 in
blank = prs.slide_layouts[6]
NS = "http://schemas.openxmlformats.org/presentationml/2006/main"
for i, (img, note) in enumerate(zip(shots, notes)):
    s = prs.slides.add_slide(blank)
    pic = s.shapes.add_picture(str(img), 0, 0, prs.slide_width, prs.slide_height)
    alt = (titles[i] if i < len(titles) else f"Slide {i + 1}") + ". Final state of the HTML slide."
    pic._element.nvPicPr.cNvPr.set("descr", alt)
    pic._element.nvPicPr.cNvPr.set("name", f"Slide {i + 1} picture")
    s.notes_slide.notes_text_frame.text = note
    tr = etree.fromstring(f'<p:transition xmlns:p="{NS}" spd="med"><p:fade/></p:transition>')
    s._element.insert(list(s._element).index(s._element.find(f"{{{NS}}}clrMapOvr")) + 1 if s._element.find(f"{{{NS}}}clrMapOvr") is not None else len(s._element), tr)
prs.core_properties.title = "Calibration Drift in AI Head-CT Triage (ENBM-13), research prototype"
prs.core_properties.author = " and ".join(K["team"])
out = ROOT / K["out_pptx"]
prs.save(out)
print("wrote", out, out.stat().st_size // 1024, "KB")
