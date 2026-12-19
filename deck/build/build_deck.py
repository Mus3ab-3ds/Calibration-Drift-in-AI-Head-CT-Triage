"""Build the 9-slide ISEF deck: deck/index.html (one offline file), deck/NUMBERS.md and deck/speaker_notes.md.

Reads: config.yaml (design tokens, deck settings), results/*.csv and outputs/recipe.json (via deck_numbers.py),
deck/assets/*.png (masked app screenshots from capture.py), app/assets/fonts/Outfit-Bold.ttf, presentation/assets/ (poster art).
Never reads sealed logits. Fonts, pictures and script are embedded, so the file needs no network.
Run:  python deck/build/build_deck.py
"""
import base64
import io
import json
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / ".pydeps"), str(ROOT / ".pydeps_deck"), str(Path(__file__).resolve().parent)]

import segno
import yaml
from PIL import Image

import charts
from charts import ICONS, minus
from deck_numbers import LEDGER, load, one_dec, reg

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
D, K = CFG["design"], CFG["deck"]
COL, TIER, SH = D["colors"], D["tiers"], D["shape"]
DECK = ROOT / K["dir"]
ASSETS = DECK / "assets"
PX = K["px"]
A = K["anim_ms"]
N = load()
SHAPE = {"Routine": "●", "Uncertain": "◆", "Urgent": "▲"}


# ---------------------------------------------------------------- pictures
def b64(path, mime):
    return f"data:{mime};base64," + base64.b64encode(Path(path).read_bytes()).decode()


def rects(name):
    return json.loads((ASSETS / "capture_rects.json").read_text())[name]


def crop(name, box_css, out, pad=8):
    """Crop a masked screenshot by CSS-pixel box (x, y, w, h); the pictures are 2x."""
    s = rects(name)["scale"]
    x, y, w, h = box_css
    im = Image.open(ASSETS / f"{name}.png")
    box = [round((x - pad) * s), round((y - pad) * s), round((x + w + pad) * s), round((y + h + pad) * s)]
    im.crop(box).save(ASSETS / out, optimize=True)
    return ASSETS / out


def find(name, title, kind="section"):
    return next(r for r in rects(name)["panels"] if r["title"] == title and r["kind"] == kind)


def union(rs):
    x0 = min(r["x"] for r in rs); y0 = min(r["y"] for r in rs)
    x1 = max(r["x"] + r["w"] for r in rs); y1 = max(r["y"] + r["h"] for r in rs)
    return x0, y0, x1 - x0, y1 - y0


def make_crops():
    card = union([find("demo", t) for t in ("Study", "Triage tier", "Scores")])
    tab = find("worklist_sorted", "Worklist", "table")
    # the table up to the Probability column; the Source column only says "cached validation"
    width = find("worklist_sorted", "Source", "th")["x"] - tab["x"]
    assert width == find("worklist_fifo", "Source", "th")["x"] - find("worklist_fifo", "Worklist", "table")["x"]
    lab = find("lab", "Queue lab", "svg")
    return {
        "card": crop("demo", card, "crop_card.png"),
        "fifo": crop("worklist_fifo", (tab["x"], tab["y"], width, tab["h"]), "crop_worklist_fifo.png", pad=3),
        "sorted": crop("worklist_sorted", (tab["x"], tab["y"], width, tab["h"]), "crop_worklist_sorted.png", pad=3),
        "lab": crop("lab", (lab["x"], lab["y"], lab["w"], lab["h"] + 30), "crop_lab.png", pad=10),
    }


def qr_svg(url):
    q = segno.make(url, error="m")
    buf = io.BytesIO()
    q.save(buf, kind="svg", scale=1, border=2, dark=COL["navy"], light=COL["panel"], xmldecl=False, svgns=True, omitsize=True)
    svg = buf.getvalue().decode()
    (ASSETS / "qr_matrix.json").write_text(json.dumps({"url": url, "border": 2, "matrix": [[int(bool(v)) for v in row] for row in q.matrix]}))
    return svg.replace("<svg ", '<svg role="img" aria-label="QR code for the project GitHub page" class="qr" shape-rendering="crispEdges" ', 1)


# ---------------------------------------------------------------- small HTML helpers
def mark(tier, cls=""):
    t = TIER[tier]
    return f'<span class="mk {cls}" style="background:{t["fill"]};color:{t["glyph"]}" aria-hidden="true">{SHAPE[tier]}</span>'


def rv(i, inner, tag="div", cls="", extra=""):
    return f'<{tag} class="rv {cls}" style="--i:{i}" {extra}>{inner}</{tag}>'


def tag(text, cls="tag"):
    return f'<span class="{cls}">{escape(text)}</span>'


def footer(n, total):
    return (f'<footer class="foot"><span>Calibration Drift in AI Head-CT Triage · {escape(K["code"])}</span>'
            f'<span>Research prototype. Not a medical device.</span><span class="pg">{n} / {total}</span>'
            f'<span class="prog" style="--p:{n / total:.4f}"></span></footer>')


def title(t, sub=None):
    s = f'<p class="sub">{sub}</p>' if sub else ""
    return f'<header class="hd"><h2>{escape(t)}</h2>{s}</header>'


# ---------------------------------------------------------------- slides
def slides(cr):
    n = N
    S = []
    total = 9
    ai, ash, drop, nn = n["auc"]["internal"], n["auc"]["shifted"], n["drop"], n["n"]
    pre = CFG["preprocess"]

    # 1 Title ---------------------------------------------------------
    reg(1, "Project code", K["code"], "config.yaml", "deck.code (poster: CODE: ENBM-13)")
    S.append(dict(cls="title", body=f"""
      <div class="t-top">
        {rv(0, f'<img class="isef" src="{b64(ROOT / "presentation/assets/isef_logo.png", "image/png")}" alt="ISEF, Society for Science and the Future">')}
        {rv(1, '<span class="pill">Research prototype</span>')}
      </div>
      <div class="t-main">
        {rv(1, 'Calibration Drift in AI <span class="nw">Head-CT Triage</span>', 'h1')}
        {rv(3, 'How much of an AI triage tool’s benefit survives a change of scanner maker?', 'p', 'lead')}
        <div class="ecgwrap">{charts.ecg(1180, 100, 4)}</div>
        {rv(9, '<span>' + '</span><span class="dot">·</span><span>'.join(escape(t) for t in K['team']) + '</span>', 'p', 'team')}
        {rv(10, f'<span class="code">{escape(K["code"])}</span> Biomedical engineering', 'p', 'meta')}
      </div>
      {rv(6, f'<img class="seal" src="{b64(ROOT / "presentation/assets/moe_seal.png", "image/png")}" alt="Ministry of Education and Technical Education seal">', 'div', 'sealwrap pop-in')}
    """, notes="""Good morning. We are Mohamed Khalifa and Magdy Mohamed. Hospitals now use AI to move likely brain bleeds to the front of the reading list. We asked a simple question: if that AI meets scans from a different scanner maker, how much of its benefit is left? This is a research prototype, tested in simulation. It is not a medical device."""))

    # 2 Problem -------------------------------------------------------
    order = K["queue_demo"]["order"]
    toks = "".join(
        (f'<span class="tk b arr" style="--j:{i}">{ICONS["clock"]}</span>' if t == "B" else f'<span class="tk n arr" style="--j:{i}"></span>')
        for i, t in enumerate(order))
    reg(2, "Calibration example (definition, not a result)", "70%", "reports/results_summary.md", "section 'What I found', item 3: 'when the AI says 70%, is it right about 70% of the time?'")
    S.append(dict(cls="", body=f"""
      {title('A brain bleed can wait behind normal scans')}
      <div class="grid2 g-prob">
        <div class="col">
          {rv(0, f'''<div class="cap">Reading list in arrival order (FIFO) {tag('illustrative, not results', 'ill')}</div>
            <div class="lane big"><span class="readr" aria-hidden="true">{ICONS["reader"]}</span>{toks}</div>
            <div class="legend"><span class="tk b mini"></span> bleed, waiting <span class="tk n mini"></span> normal scan <span class="sep">·</span> read left to right</div>''', 'div', 'card')}
          <ul class="pts">
            {rv(6, f'<span class="bi">{ICONS["stack"]}</span><span>Most hospitals read head CT scans in arrival order (first in, first out).</span>', 'li')}
            {rv(7, f'<span class="bi">{ICONS["bars"]}</span><span>AI triage scores every scan and moves likely bleeds up the list.</span>', 'li')}
            {rv(8, f'<span class="bi">{ICONS["net"]}</span><span>These tools are usually tested on the scanner maker they were trained on.</span>', 'li')}
          </ul>
        </div>
        <div class="col">
          {rv(10, '<div class="q-k">Research question</div><p>When the scanner maker changes, how much of the AI’s ranking, its calibration and its queue benefit is left?</p>', 'div', 'card q')}
          {rv(12, f'''<div class="q-k">Calibration, in one line</div>
             <div class="cal"><div class="cal-gauge" aria-hidden="true"><span class="cal-say">AI says <b>70%</b></span><span class="cal-real">about <b>70%</b> are bleeds</span></div></div>
             <p>A calibrated model is honest about its confidence: of all scans it gives 70%, about 70% really are bleeds.</p>''', 'div', 'card def')}
        </div>
      </div>
      {footer(2, total)}""",
        notes="""Most hospitals read head CT scans in the order they arrive, so a bleed can sit behind a line of normal scans while the clock runs. AI triage tools give every scan a score and push likely bleeds to the top. They are usually checked on the same scanner maker they were trained on. Our question is what happens on a new maker. Does the ranking hold? Does the confidence stay honest? That honesty is what calibration means. And does the queue still get faster?"""))

    # 3 Method --------------------------------------------------------
    steps = [
        ("stack", "DICOM study", "the series with the most slices"),
        ("hu", "Hounsfield units", f"slices averaged into about {pre['target_slab_mm']:g} mm slabs"),
        ("window", "Brain window", f"centre {pre['window_center_hu']}, width {pre['window_width_hu']} HU, {pre['image_size']} × {pre['image_size']} px"),
        ("net", "Frozen ResNet50", "ImageNet weights, never retrained"),
        ("bars", "Linear head", f"{n['seeds']} seeds; mean of the top {n['k']} slabs"),
        ("sigmoid", "Platt scaling", "fitted on validation only"),
        (None, "Tier", "Routine, Uncertain or Urgent"),
    ]
    reg(3, "Slab thickness (mm)", f"{pre['target_slab_mm']:g}", "config.yaml", "preprocess.target_slab_mm (line 27)")
    reg(3, "Brain window centre / width (HU)", f"{pre['window_center_hu']} / {pre['window_width_hu']}", "config.yaml", "preprocess.window_center_hu, window_width_hu (lines 31-32)")
    reg(3, "Image size (px)", pre["image_size"], "config.yaml", "preprocess.image_size (line 33)")
    reg(3, "Seeds", n["seeds"], "outputs/recipe.json", "seeds [0, 1, 2]")
    reg(3, "Top-k slabs", n["k"], "outputs/recipe.json", "k")
    pipe = []
    for i, (ic, h, s) in enumerate(steps):
        top = ICONS[ic] if ic else f'<div class="tiers">{mark("Routine")}{mark("Uncertain")}{mark("Urgent")}</div>'
        pipe.append(rv(1 + i * 0.8, f'<div class="ps-top"><span class="ps-n">{i + 1}</span>{top}</div><div class="ps-h">{escape(h)}</div><div class="ps-s">{escape(s)}</div>', "div", "ps"))
    tot = n["total"]
    for k, lab in (("train", "Train"), ("val", "Validation"), ("test", "Internal test"), ("shifted", "Shifted test")):
        reg(3, f"{lab} studies", nn[k], "results/audit_per_split.csv", f"row {k}, column studies")
    reg(3, "Total studies", tot, "results/audit_per_split.csv", "sum of column studies (367+79+78+175)")
    reg(3, "Bleed share internal test / shifted (%)", f"{n['prev']['test']} / {n['prev']['shifted']}", "results/audit_per_split.csv", "rows test, shifted; column prevalence_pct")

    def seg(k, label, cls, j, sealed=False):
        lock = ICONS["lock"] if sealed else ""
        return f'<div class="seg {cls}" style="flex:{nn[k]};--j:{j}"><b>{nn[k]}</b><span>{lock}{escape(label)}</span></div>'
    under = lambda k, sub: f'<div style="flex:{nn[k]}">{sub}</div>'
    S.append(dict(cls="", body=f"""
      {title('From a head CT to a calibrated probability')}
      <div class="pipe">{''.join(pipe)}<div class="track" aria-hidden="true"><span class="pulse loop"></span></div></div>
      <div class="splitwrap">
        {rv(7, '<div class="split-k"><span>Toshiba</span><span>GE, Siemens, Philips</span></div>')}
        <div class="bar">{seg("train", "Train", "s1", 0)}{seg("val", "Validation", "s2", 1)}{seg("test", "Internal test", "s3", 2, True)}{seg("shifted", "Shifted test", "s4", 3, True)}</div>
        {rv(11, f'<div class="under">{under("train", "")}{under("val", "")}{under("test", f"sealed<br>{n['prev']['test']}% bleeds")}{under("shifted", f"sealed, {n['prev']['shifted']}% bleeds")}</div>')}
        {rv(12, f'{tot} head CT studies from the Moscow MosMedData set. Each study is in one set only. Hypotheses were preregistered before the two sealed sets were scored, once.', 'p', 'note-s')}
      </div>
      {footer(3, total)}""",
        notes=f"""Here is the pipeline, left to right. We take the CT series with the most slices, convert it to Hounsfield units, stack thin slices into slabs of about five millimetres, and view each slab through a brain window. A ResNet50 trained on everyday photos turns each slab into features. We never retrained it. Only a small linear head learns, with three random seeds. The study score is the mean of the ten highest slab scores, and Platt scaling turns it into a probability. We trained only on Toshiba scans. Then we scored two sealed sets, one time: new Toshiba scans and {nn['shifted']} scans from GE, Siemens and Philips."""))

    # 4 App -----------------------------------------------------------
    card = N["cards"][0]
    p_card = float(card["saved_probability"])
    reg(4, "Demo card A score / probability / tier (illustrative, not results)", f"{float(card['saved_score']):.2f} / {p_card:.2f} / {card['tier']}",
        "results/demo_match_check.csv", "row 1 (validation study ...06090015), columns saved_score, saved_probability, tier; in the screenshot and the meter")
    reg(4, "Tier cutoffs", "0.149 / 0.612", "reports/decision_log.md",
        "line 50: cutoffs 0.14878 and 0.61200 from simulate_h3.cutoffs() on validation; also reports/limitations.md line 19")
    reg(4, "Other numbers inside the screenshot (study ID tail)", "as captured", "deck/assets/demo.png", "app output for validation study A, demo mode; app/app.py")
    lo_c, hi_c = 0.149, 0.612
    meter = f'''<div class="meter" style="--lo:{lo_c};--hi:{hi_c};--p:{p_card:.4f}">
        <div class="m-bar"><span class="m-r"></span><span class="m-u"></span><span class="m-g"></span></div>
        <div class="m-tick" style="left:calc({lo_c} * 100%)"><span>0.149</span></div>
        <div class="m-tick" style="left:calc({hi_c} * 100%)"><span>0.612</span></div>
        <div class="needle"><span class="nv" data-count="{p_card:.2f}" data-dec="2">{p_card:.2f}</span></div>
        <div class="m-tiers"><span>{mark("Routine")}Routine</span><span>{mark("Uncertain")}Uncertain</span><span class="urg">{mark("Urgent", "pop-in")}Urgent</span></div>
      </div>'''
    S.append(dict(cls="", body=f"""
      {title('The app turns one head CT into a report card', 'Real screenshot, demo mode, a saved validation study. <b class="illi">Illustrative, not results.</b>')}
      <div class="grid2 g-app">
        {rv(1, f'<img class="shot" src="{b64(cr["card"], "image/png")}" alt="App report card: study ID masked to its last 8 characters, tier Urgent, probability 0.79, score 2.63">', 'div', 'shotwrap tilt')}
        <div class="col">
          {rv(2, f'<div class="cap">Where this probability sits</div>{meter}', 'div', 'card')}
          <ol class="steps">
            {rv(8, '<b>Score.</b> Mean of the top 10 slab scores, averaged over the 3 heads.', 'li')}
            {rv(9, '<b>Probability.</b> The score after Platt scaling, fitted on validation data.', 'li')}
            {rv(10, '<b>Tier.</b> Two cutoffs set on validation data. Each tier has a word, a shape and a colour.', 'li')}
          </ol>
        </div>
      </div>
      {footer(4, total)}""",
        notes="""This is our app, running on one laptop with nothing sent online. Here it shows a saved validation study. The card gives three things. The score is the average of the ten strongest slabs. The probability is that score after calibration on validation data. The tier comes from two cutoffs, also set on validation data: below 0.149 is Routine, 0.612 and above is Urgent. Every tier has a word, a shape and a colour, so it never depends on colour alone. The card never says a bleed was found."""))

    # 5 Inside the app -----------------------------------------------
    reg(5, "Numbers inside the worklist screenshots (arrival numbers, probabilities, ID tails)", "as captured", "deck/assets/worklist_fifo.png, worklist_sorted.png",
        "app output (src/worklist.py) for the cached validation studies; illustrative, not results")
    reg(5, "Numbers inside the Queue lab screenshot (axes, break-even 0.60)", "as captured", "deck/assets/lab.png",
        "app output (src/queue_lab.py) reading results/h2_sweep.csv and results/h2_break_even.csv at the saved setting")
    S.append(dict(cls="", body=f"""
      {title('Inside the app: the worklist and the queue lab', 'Real screenshots of cached validation studies; IDs cut to their last 8 characters. <b class="illi">Illustrative, not results.</b>')}
      <div class="grid2 g-in">
        <div class="col">
          <div class="cap swap"><span class="a">Worklist in arrival order (FIFO)</span><span class="b">{ICONS["sort"]} Same studies, sorted by probability</span></div>
          <div class="xfade">
            <img class="shot" src="{b64(cr["fifo"], "image/png")}" alt="Worklist in arrival order">
            <img class="shot top" src="{b64(cr["sorted"], "image/png")}" alt="Worklist sorted by probability, Urgent studies first">
          </div>
        </div>
        <div class="col">
          {rv(1, 'Queue lab: the simulator behind hypothesis 2', 'div', 'cap')}
          {rv(2, f'<img class="shot" src="{b64(cr["lab"], "image/png")}" alt="Queue lab chart: bleed wait against AUC, saved setting">', 'div', 'shotwrap')}
          {rv(14, 'Live mode can also score a DICOM folder on the laptop. Those scores are not project results.', 'p', 'small')}
        </div>
      </div>
      {footer(5, total)}""",
        notes="""Two more parts of the app. On the left is the worklist. It starts in arrival order. Then the same studies are sorted by probability, and the Urgent ones rise to the top. On the right is the queue lab. It runs the same simulator we used for our second hypothesis, so you can change how busy the readers are and watch what happens to bleed waiting times. The app also has a live mode for a DICOM folder, but live scores are not part of our results."""))

    # 6 Results 1 -----------------------------------------------------
    for k, lab in (("internal", "AUC internal test"), ("shifted", "AUC shifted set")):
        reg(6, lab, f"{n['auc'][k][3]} [{n['auc'][k][4]}, {n['auc'][k][5]}]", "results/sealed_headline.csv", f"row {k}, column auc")
    reg(6, "AUC drop (H1)", f"{drop[3]} [{drop[4]}, {drop[5]}]", "results/sealed_h1.csv", "row 'AUC drop (internal - shifted)'")
    for k, lab in (("internal", "internal"), ("shifted", "shifted, raw")):
        reg(6, f"Calibration slope {lab}", f"{n['slope'][k][3]} [{n['slope'][k][4]}, {n['slope'][k][5]}]", "results/sealed_headline.csv", f"row {k}, column slope")
        reg(6, f"ECE {lab}", n["ece"][k][3], "results/sealed_headline.csv", f"row {k}, column ece")
    reg(6, "Calibration slope shifted, cross-fitted Platt", f"{n['cf_slope'][3]} [{n['cf_slope'][4]}, {n['cf_slope'][5]}]", "results/sealed_shift_calibration.csv", "row 'cross-fitted Platt on shifted', column slope")
    reg(6, "ECE shifted, cross-fitted Platt", n["cf_ece"][3], "results/sealed_shift_calibration.csv", "row 'cross-fitted Platt on shifted', column ece")
    reg(6, "Seed AUC SD internal / shifted", f"{n['seed_sd']['internal']} / {n['seed_sd']['shifted']}", "results/sealed_seed_auc.csv", "column sd")
    reg(6, "Study counts on tiles", f"{nn['test']} / {nn['shifted']}", "results/audit_per_split.csv", "rows test, shifted")
    navy, teal = COL["navy"], COL["panel_border"]
    tile = lambda i, v, who, cnt, c: rv(i, f'''<div class="tile-k"><span class="sw" style="background:{c}"></span>{escape(who)}<span class="nn">n = {cnt}</span></div>
        <div class="tile-v" data-count="{v[0]}" data-dec="{len(v[3].split('.')[1])}">{v[3]}</div>
        <div class="tile-s">AUC, 95% CI {v[4]} to {v[5]}</div>
        <div class="auc-bar" style="--a:{v[0]};--c:{c}"><span></span></div>''', 'div', 'tile')
    forest = charts.slope_forest([
        ("Toshiba, internal", n["slope"]["internal"], navy, False, n["ece"]["internal"][3]),
        ("Other makers, raw", n["slope"]["shifted"], teal, False, n["ece"]["shifted"][3]),
        ("Other makers, refitted*", n["cf_slope"], teal, True, n["cf_ece"][3]),
    ])
    S.append(dict(cls="", body=f"""
      {title('Ranking held within noise; the calibration slope drifted')}
      <div class="grid2 g-res">
        <div class="col">
          <div class="tiles">{tile(1, ai, 'Toshiba, internal', nn['test'], navy)}{tile(2, ash, 'GE, Siemens, Philips', nn['shifted'], teal)}</div>
          {rv(5, f'''<div class="cap">AUC drop, internal minus shifted, with 95% CI</div>{charts.auc_drop(drop, navy)}
             <div class="verdict"><span class="vd stamp">H1 not supported</span><span>The interval includes 0, so the drop could be chance.</span></div>''', 'div', 'card chartcard')}
        </div>
        {rv(3, f'''<div class="cap">Calibration slope, 95% CI. Each dot starts at the ideal, 1.</div>{forest}
           <p class="small">Below 1: probabilities too extreme. *Platt scaling refitted on the other makers' own labelled scans, cross-fitted so no scan is scored by a fit that saw it.
           ECE: expected calibration error, 0 is ideal. Seed-to-seed AUC standard deviation: {n['seed_sd']['internal']} internal, {n['seed_sd']['shifted']} shifted.</p>''', 'div', 'card chartcard')}
      </div>
      {footer(6, total)}""",
        notes=f"""Now the sealed results. On new Toshiba scans the AUC was {ai[3]}. On the other makers it was {ash[3]}. The drop of {drop[3]} has a confidence interval from minus {drop[4].lstrip('-')} to {drop[5]}, which includes zero. So our first hypothesis was not supported: with this many scans we cannot tell the drop from chance. Calibration looked different. Watch the dots: each starts at the ideal slope of one. On the other makers the slope drifted to {n['slope']['shifted'][3]}, and its whole interval sits below one, which means the probabilities were too extreme. When we refitted Platt scaling on the new makers' own labelled scans, the slope came back to {n['cf_slope'][3]} and the calibration error fell to {n['cf_ece'][3]}. The three seeds agreed closely, with standard deviations of {n['seed_sd']['internal']} and {n['seed_sd']['shifted']}."""))

    reg(6, "Axis tick labels, ideal slope 1, ECE ideal 0, no-drop line 0.0", "scale marks, not data", "deck/build/charts.py", "slope_forest and auc_drop axes: slope 0, 0.5, 1, 1.5, 2; AUC drop -0.1, 0.0, 0.1, 0.2; 1 is the definition of a perfect slope, 0 of a perfect ECE")
    # 7 Results 2: queue ---------------------------------------------
    pts = n["h2"]
    be = float(n["be_main"])
    hl = next(p for p in pts if abs(p[0] - 0.8) < 1e-9)
    tok = {"d": minus(one_dec(hl[1])), "lo": minus(one_dec(hl[2])), "hi": minus(one_dec(hl[3]))}
    reg(7, "FIFO bleed P95 wait, main setting (simulation)", f"{one_dec(n['fifo_p95'])} min", "results/h2_sweep.csv", "rows utilization 0.85, readers 2, prevalence 0.1, median 10.0; column fifo_bleed_p95 (61.606...)")
    reg(7, "P95 change at AUC 0.80 (simulation)", f"{one_dec(hl[1])} [{one_dec(hl[2])}, {one_dec(hl[3])}] min", "results/h2_sweep.csv", "same rows, auc 0.8; mean_diff, ci_low, ci_high")
    reg("7 (notes)", "P95 change at AUC 0.50, random order (simulation)", f"+{one_dec(pts[0][1])} min", "results/h2_sweep.csv", "same rows, auc 0.5; mean_diff")
    reg(7, "Curve points AUC 0.50 to 0.99 (simulation)", "plotted, not labelled", "results/h2_sweep.csv", "same rows; auc, mean_diff, ci_low, ci_high")
    reg(7, "Break-even AUC, main setting", n["be_main"], "results/h2_break_even.csv", "row 0.85, 2, 0.1; column break_even_auc (0.6)")
    reg(7, "Break-even AUC range, all settings", f"{n['be_min']} to {n['be_max']}", "results/h2_break_even.csv", "min and max of column break_even_auc")
    reg(7, "This model's AUC band on the chart", f"{ash[3]} to {ai[3]}", "results/sealed_headline.csv", "column auc, rows shifted and internal")
    s = CFG["presentation"]["h2_setting"]
    reg(7, "Assumed setting: utilization / readers / bleed share / median read", f"{s['utilization']} / {s['readers']} / {round(s['prevalence'] * 100)}% / {s['median_read_min']:g} min",
        "results/h2_sweep.csv", "columns utilization, readers, prevalence, median_read_min of the plotted rows")
    order_ai = K["queue_demo"]["ai_order"]
    assert sorted(order_ai) == list(range(len(order)))
    fifo_lane = "".join(f'<span class="tk {"b" if t == "B" else "n"}"></span>' for t in order)
    ai_lane = "".join(f'<span class="tk {"b" if t == "B" else "n"} mv" style="--from:{i};--to:{order_ai.index(i)};--j:{i}"></span>' for i, t in enumerate(order))
    S.append(dict(cls="", body=f"""
      {title(f'In simulation, AI order beat FIFO above AUC {n["be_main"]}')}
      <div class="grid2 g-q">
        <div class="col">
          {rv(0, f'''<div class="cap">The same arrivals, two orders {tag('illustrative, not results', 'ill')}</div>
            <div class="lane-k">Arrival order (FIFO)</div><div class="lane">{fifo_lane}</div>
            <div class="lane-k">AI order, by score <span class="sortchip">{ICONS["sort"]}</span></div><div class="lane ai">{ai_lane}</div>
            <p class="small">It only has to put bleeds ahead of most normal scans.</p>''', 'div', 'card')}
          {rv(4, f'''<div class="q-k">Simulation with assumed values</div>
            <div class="chips"><span>{s['utilization']} busy</span><span>{s['readers']} readers</span><span>{round(s['prevalence'] * 100)}% bleeds</span><span>{s['median_read_min']:g} min median read</span></div>
            <p>With FIFO the slowest 5% of bleeds waited <b>{one_dec(n['fifo_p95'])} min</b> or more. Break-even ranged {n['be_min']} to {n['be_max']} across settings.</p>''', 'div', 'card def sim')}
        </div>
        {rv(1, f'''<div class="cap">Change in the 95th-percentile wait of bleeds vs FIFO, minutes (below 0: bleeds read sooner)</div>
          {charts.h2_curve(pts, be, (ash[0], ai[0]), 0.8, tok)}''', 'div', 'card chartcard')}
      </div>
      {footer(7, total)}""",
        notes=f"""Better ranking only matters if it changes waiting times, so we built a queue simulation with assumed hospital numbers, not measurements. On the left, the same arrivals in two orders: the AI pulls the bleeds forward. On the right, each point is a simulated AI with a given AUC. Below zero means the slowest bleeds are read sooner than with first in, first out. With FIFO, the slowest five percent of bleeds waited {one_dec(n['fifo_p95'])} minutes or more. At an AUC of 0.8, AI order cut that by {one_dec(-hl[1])} minutes. A random AI made it {one_dec(pts[0][1])} minutes worse. AI order beat FIFO from an AUC of {n['be_main']}, and our model, at {ash[3]} to {ai[3]}, sits well above that line. So our second hypothesis was supported, in simulation."""))

    reg(7, "Axis tick labels (AUC 0.5, 0.6, 0.7, 0.8, 0.9, 1.0; minutes -60, -40, -20, 0, +20, +40)", "scale marks, not data", "deck/build/charts.py", "h2_curve axes; FIFO 0 is the reference line")
    reg("all", "Slide counters (n / 9), step numbers 1 to 7, illustration of 10 queue tokens with 2 bleeds", "labels, not data", "config.yaml", "deck.queue_demo (illustrative, not results)")
    # 8 Honest findings ----------------------------------------------
    h3 = n["h3"]
    reg(8, "H3 B0 / B1 / B2 (simulation)", f"{one_dec(h3['B0'])} / {one_dec(h3['B1'])} / {one_dec(h3['B2'])} min", "results/h3_main.csv", "columns B0, B1, B2")
    reg(8, "Settings-only baseline AUC", f"{n['base_auc'][3]} [{n['base_auc'][4]}, {n['base_auc'][5]}]", "results/sealed_baseline.csv", "row 'Metadata baseline AUC (internal test)'")
    reg(8, "Image minus baseline AUC", f"{n['base_diff'][3]} [{n['base_diff'][4]}, {n['base_diff'][5]}]", "results/sealed_baseline.csv", "row 'Difference (image - baseline)'")
    reg(8, "ECE internal / shifted", f"{n['ece']['internal'][3]} / {n['ece']['shifted'][3]}", "results/sealed_headline.csv", "column ece")
    mx = max(h3["B0"], h3["B1"])
    h3bars = "".join(
        f'<div class="hb"><span class="hb-k">{escape(lab)}</span><span class="hb-bar" style="--w:{v / mx:.4f};--j:{j}"></span><b>{one_dec(v)} min</b></div>'
        for j, (lab, v) in enumerate((("Toshiba", h3["B0"]), ("Other makers", h3["B1"]), ("Recalibrated", h3["B2"]))))
    fc = lambda i, sym, verdict, head, body: rv(i, f'''<div class="fh"><span class="sym" aria-hidden="true">{sym}</span><span class="vd stamp" style="--k:{i}">{escape(verdict)}</span></div>
        <div class="ft">{escape(head)}</div>{body}''', 'div', 'card fcard')
    S.append(dict(cls="", body=f"""
      {title('What held up, and what did not')}
      <div class="fgrid">
        {fc(1, '✕', 'H1 not supported', 'AUC and calibration on other makers',
            f'<p>AUC fell from {ai[3]} to {ash[3]}, but the 95% CI of the drop ({minus(drop[4])} to {drop[5]}) includes 0. Calibration error did not rise ({n["ece"]["internal"][3]} to {n["ece"]["shifted"][3]}).</p>')}
        {fc(2, '✓', 'H2 supported, in simulation', 'A break-even AUC exists',
            f'<p>AI order beat FIFO from AUC {n["be_main"]} at the main setting. This model, at {ash[3]} to {ai[3]}, is above that line.</p>')}
        {fc(3, '○', 'H3 could not be tested', 'No benefit was lost to win back',
            f'<p>Tier benefit over FIFO, slowest 5% of bleeds (simulation). Recalibration made fewer bleeds Urgent.</p><div class="h3bars">{h3bars}</div>')}
        {fc(4, '!', 'Biggest lesson', 'Check what the model learned',
            f'<p>A model given only scan settings, no images, reached AUC {n["base_auc"][3]} [{n["base_auc"][4]}, {n["base_auc"][5]}]. The image model was not clearly better (difference {n["base_diff"][3]}).</p>')}
      </div>
      <div class="frow">
        {rv(9, f'<span class="badge" aria-hidden="true">✔</span>{escape(K["reviewer_line"])}.', 'div', 'card rev')}
        {rv(10, 'Limits: small sealed sets, one city’s data, scanner maker mixed with batch, and queue numbers are simulated.', 'div', 'note')}
      </div>
      {footer(8, total)}""",
        notes=f"""Here is the scorecard. Hypothesis one, a real drop on new makers, was not supported. The drop was inside the noise, and calibration error did not rise. Hypothesis two was supported in simulation: there is a break-even AUC, about {n['be_main']}, and our model is above it. Hypothesis three could not be tested, because no benefit was lost on the new makers, so there was nothing to win back. Recalibration made the probabilities more accurate, but fewer bleeds crossed the Urgent cutoff, so the tier benefit fell from {one_dec(h3['B1'])} to {one_dec(h3['B2'])} minutes. Our biggest lesson: a model that saw only the scanner settings, no images at all, scored {n['base_auc'][3]}. A good AUC does not prove the model looks at the bleed. Our work was reviewed by a biomedical engineer, who signed a letter of support."""))

    reg(9, "Settings-only baseline AUC", n['base_auc'][3], "results/sealed_baseline.csv", "row 'Metadata baseline AUC (internal test)'")
    # 9 Conclusion ---------------------------------------------------
    S.append(dict(cls="end", body=f"""
      {title('Check the AI again whenever the scanner changes')}
      <div class="grid2 g-end">
        <ol class="take">
          {rv(1, f'<span class="ti">{ICONS["stack"]}</span><div><b>Test on each new scanner maker.</b> Measure ranking and calibration before an AI reorders a real reading list.</div>', 'li')}
          {rv(3, f'<span class="ti">{ICONS["sigmoid"]}</span><div><b>Recheck the cutoffs.</b> Recalibrating changes the probabilities, and with them which scans reach Urgent.</div>', 'li')}
          {rv(5, f'<span class="ti">{ICONS["bars"]}</span><div><b>Compare with a settings-only model.</b> On our data it reached AUC {n['base_auc'][3]} with no images.</div>', 'li')}
        </ol>
        {rv(7, f'''{qr_svg(K["github"])}
          <div class="ql">Code, results and the app</div>
          <a class="url" href="{escape(K["github"])}">{escape(K["github"].replace("https://", "")).replace("/", "/<wbr>")}</a>''', 'div', 'card qrcard pop-in')}
      </div>
      <div class="ecgend">{charts.ecg(1728, 70, 6, "ecg draw slow")}</div>
      {rv(10, f'<div class="note">Research prototype. Not a medical device. Not for patient care.</div><p class="thanks">Thank you<span>{escape(" and ".join(K["team"]))}</span></p>', 'div', 'endrow')}
      {footer(9, total)}""",
        notes="""To close, three things we would tell anyone deploying an AI triage tool. First, test it on every new scanner maker, for ranking and for calibration. Second, if you recalibrate, recheck the cutoffs, because the tiers change too. Third, compare it with a model that only sees scan settings, because a high AUC can come from scan settings alone. Our code and results are on GitHub through this QR code. Thank you."""))
    return S


# ---------------------------------------------------------------- CSS / JS
def css():
    c, t = COL, TIER
    font = b64(ROOT / D["fonts"]["heading_file"], "font/ttf")
    body = ", ".join(f'"{f}"' if " " in f else f for f in D["fonts"]["body_stack"])
    sym = ", ".join(f'"{f}"' for f in D["fonts"]["symbol_stack"][:2]) + ", sans-serif"
    W, H = K["stage"]["width"], K["stage"]["height"]
    inner = N["n"]["train"] + N["n"]["val"] + N["n"]["test"]
    return f"""
@font-face {{ font-family: "Outfit"; src: url({font}) format("truetype"); font-weight: 700; font-display: block; }}
:root {{
  --navy:{c['navy']}; --text:{c['text']}; --text2:{c['text_2']}; --rule:{c['rule']}; --axis:{c['axis']};
  --panel:{c['panel']}; --soft:{c['panel_soft']}; --border:{c['panel_border']}; --pillbg:{c['pill_bg']}; --pillb:{c['pill_border']};
  --h1:{c['header_1']}; --h2:{c['header_2']}; --h3:{c['header_3']}; --nbg:{c['note_bg']}; --nbar:{c['note_bar']}; --ntext:{c['note_text']};
  --ill:{c['illustrative']}; --even:{c['table_even_row']};
  --rt:{t['Routine']['fill']}; --uc:{t['Uncertain']['fill']}; --ug:{t['Urgent']['fill']}; --ug-soft:{t['Urgent']['soft']};
  --bg1:{c['page_bg_1']}; --bg2:{c['page_bg_2']}; --bg3:{c['page_bg_3']};
  --rad:26px; --shadow:{SH['panel_shadow']};
  --rv:{A['reveal']}ms; --stag:{A['stagger']}ms; --draw:{A['draw']}ms; --q:{A['queue']}ms; --sl:{A['slide']}ms;
  --ease:cubic-bezier(.2,.7,.2,1); --spring:cubic-bezier(.34,1.56,.64,1);
  --s:1;
}}
* {{ box-sizing:border-box; }}
html, body {{ margin:0; height:100%; background:{c['header_1']}; overflow:hidden; }}
body {{ font-family:{body}; color:var(--text); -webkit-font-smoothing:antialiased; }}
#deck {{ position:fixed; inset:0; }}
.slide {{ position:absolute; left:50%; top:50%; width:{W}px; height:{H}px; margin:-{H // 2}px 0 0 -{W // 2}px;
  transform:scale(var(--s)); transform-origin:50% 50%;
  background:radial-gradient(1200px 700px at 85% 10%, rgba(255,255,255,.55), transparent 60%), linear-gradient(135deg, var(--bg1), var(--bg2) 55%, var(--bg3));
  overflow:hidden; opacity:0; visibility:hidden; transition:opacity var(--sl) ease, visibility 0s linear var(--sl); }}
.slide.active {{ opacity:1; visibility:visible; transition:opacity var(--sl) ease; z-index:2; }}
h1, h2, .pill, .tile-v, .ps-h, .ps-n, .vd, .ft, .q-k, .cap, .lane-k, .take b, .seg b, .code, .thanks, .ql, .chips span, .hb b, .nv, .m-tiers {{ font-family:"Outfit", {body}; font-weight:700; }}
.nw {{ white-space:nowrap; }}

/* frame */
.hd {{ position:absolute; left:96px; right:96px; top:60px; }}
.hd h2 {{ margin:0; font-size:{PX['title']}px; line-height:1.12; color:var(--navy); letter-spacing:-0.5px; white-space:nowrap; }}
.hd .sub {{ margin:8px 0 0; font-size:{PX['figure']}px; color:var(--text2); }}
.illi {{ color:var(--ill); }}
.foot {{ position:absolute; left:0; right:0; bottom:0; height:60px; display:flex; align-items:center; justify-content:space-between;
  padding:0 96px; color:#fff; font-size:{PX['figure']}px; background:linear-gradient(90deg, var(--h1), var(--h2) 50%, var(--h1)); }}
.foot .pg {{ font-variant-numeric:tabular-nums; }}
.prog {{ position:absolute; left:0; top:0; height:4px; width:100%; background:var(--uc); transform-origin:0 50%; transform:scaleX(var(--p)); }}
.card {{ background:var(--panel); border:2px solid var(--border); border-radius:var(--rad); box-shadow:var(--shadow); padding:26px 32px; }}
.note {{ background:var(--nbg); border-left:6px solid var(--nbar); color:var(--ntext); border-radius:8px; padding:16px 22px; font-size:{PX['figure'] + 2}px; }}
.cap {{ font-size:{PX['small']}px; color:var(--navy); margin:0 0 14px; }}
.small {{ font-size:{PX['figure']}px; color:var(--text2); line-height:1.35; margin:14px 0 0; }}
.ill {{ font-family:{body}; font-weight:700; color:var(--ill); font-size:{PX['figure']}px; margin-left:12px; white-space:nowrap; }}
.vd {{ display:inline-block; border:2px solid var(--pillb); background:var(--pillbg); color:var(--navy); border-radius:999px; padding:4px 18px; font-size:{PX['figure']}px; white-space:nowrap; }}
.pill {{ display:inline-block; border:2px solid var(--pillb); background:var(--pillbg); color:var(--navy); border-radius:999px; padding:8px 26px; font-size:{PX['small']}px; }}
.grid2 {{ position:absolute; left:96px; right:96px; top:190px; bottom:96px; display:grid; gap:40px; }}
.col {{ display:flex; flex-direction:column; gap:26px; min-height:0; }}
.mk {{ display:inline-flex; align-items:center; justify-content:center; width:46px; height:46px; border-radius:{round(46 * SH['tier_mark_radius_ratio'])}px;
  font-family:{sym}; font-size:24px; margin-right:8px; flex:none; }}
.ic {{ width:64px; height:64px; flex:none; }}
.ic .i1 {{ fill:none; stroke:var(--navy); stroke-width:4; stroke-linecap:round; stroke-linejoin:round; }}
.ic .i2 {{ fill:none; stroke:var(--border); stroke-width:4; stroke-linecap:round; stroke-linejoin:round; }}
.ic .fillsoft {{ fill:var(--pillbg); }} .ic .fillnavy {{ fill:var(--navy); }}
.ic rect.i1[fill] {{ stroke:var(--navy); }}

/* motion: every animated element has one final state, reached when its slide plays */
.rv {{ opacity:0; transform:translateY(26px); transition:opacity var(--rv) ease, transform var(--rv) var(--ease);
  transition-delay:calc(var(--i, 0) * var(--stag) + 150ms); }}
svg .rv {{ transform:none; }}
.play .rv {{ opacity:1; transform:none; }}
.draw {{ fill:none; stroke-dasharray:1; stroke-dashoffset:1; transition:stroke-dashoffset var(--dw, var(--draw)) cubic-bezier(.45,.05,.3,1) 500ms; }}
.play .draw {{ stroke-dashoffset:0; }}
.grow-l, .grow-r {{ transform-box:fill-box; transform:scaleX(0); transition:transform 900ms var(--ease) var(--gd, 700ms); }}
.grow-l {{ transform-origin:100% 50%; }} .grow-r {{ transform-origin:0% 50%; }}
.play .grow-l, .play .grow-r {{ transform:scaleX(1); }}
.pop {{ transform-box:fill-box; transform-origin:50% 50%; transform:scale(0); transition:transform 600ms var(--spring) calc(var(--i, 3) * var(--stag) + 300ms); }}
.play .pop {{ transform:scale(1); }}
.pop-in {{ transform:scale(.6); }}
.play .pop-in {{ transform:none; transition:opacity var(--rv) ease, transform 700ms var(--spring); transition-delay:calc(var(--i, 0) * var(--stag) + 150ms); }}
.drift {{ transform:translateX(var(--dx)); transition:transform 1300ms cubic-bezier(.6,.05,.25,1) var(--dd); }}
.play .drift {{ transform:none; }}
.drop {{ transform-box:fill-box; transform-origin:50% 0; transform:scaleY(0); transition:transform 700ms var(--ease) calc(var(--i) * var(--stag) + 300ms); }}
.play .drop {{ transform:none; }}
.stamp {{ opacity:0; transform:scale(1.9) rotate(-10deg); transition:opacity 250ms ease, transform 500ms var(--spring); transition-delay:calc(var(--k, 1) * 260ms + 700ms); }}
.play .stamp {{ opacity:1; transform:none; }}

/* title */
.title .t-top {{ position:absolute; left:96px; right:96px; top:72px; display:flex; justify-content:space-between; align-items:center; }}
.title .isef {{ height:120px; display:block; }}
.title .t-main {{ position:absolute; left:96px; right:440px; top:290px; }}
.title h1 {{ font-size:104px; line-height:1.02; color:var(--navy); margin:0; letter-spacing:-1.5px; }}
.title .lead {{ font-size:{PX['lead']}px; color:var(--text2); margin:26px 0 0; max-width:1250px; line-height:1.3; }}
.ecgwrap {{ margin:30px 0 14px; width:1180px; }}
.ecgwrap svg, .ecgend svg {{ display:block; width:100%; height:auto; }}
.ecg {{ stroke:var(--border); stroke-width:5; stroke-linejoin:round; stroke-linecap:round; }}
.ecg.slow {{ --dw:2600ms; stroke-width:3; opacity:.55; }}
.team {{ font-size:{PX['lead'] + 4}px; color:var(--navy); margin:0; display:flex; gap:20px; font-weight:600; }}
.team .dot {{ color:var(--axis); }}
.meta {{ font-size:{PX['small']}px; color:var(--text2); margin:18px 0 0; }}
.code {{ display:inline-block; background:var(--navy); color:#fff; border-radius:10px; padding:4px 16px; margin-right:14px; }}
.sealwrap {{ position:absolute; right:110px; bottom:150px; width:290px; }}
.sealwrap img {{ width:100%; display:block; }}

/* slide 2 */
.g-prob {{ grid-template-columns: 1.1fr 1fr; align-items:start; }}
.lane {{ display:flex; gap:12px; align-items:center; position:relative; height:84px; }}
.lane.big {{ height:110px; padding-left:76px; }}
.readr {{ position:absolute; left:0; top:22px; }}
.readr .ic {{ width:62px; height:62px; }}
.tk {{ width:66px; height:66px; border-radius:14px; border:3px solid var(--border); background:var(--panel); display:inline-flex;
  align-items:center; justify-content:center; flex:none; position:relative; }}
.tk.b {{ background:var(--navy); border-color:var(--navy); }}
.tk.mini {{ width:26px; height:26px; border-radius:6px; vertical-align:-6px; margin:0 6px 0 0; }}
.arr {{ opacity:0; transform:translateX(320px); transition:opacity 400ms ease, transform 700ms var(--ease); transition-delay:calc(200ms + var(--j) * 120ms); }}
.play .arr {{ opacity:1; transform:none; }}
.clock {{ width:44px; height:44px; }}
.clock circle {{ fill:none; stroke:#fff; stroke-width:3; }} .clock .hub {{ fill:#fff; stroke:none; }}
.clock .hand {{ stroke:var(--uc); stroke-width:4; stroke-linecap:round; transform-origin:20px 20px; animation:spin 3s linear infinite; }}
@keyframes spin {{ to {{ transform:rotate(360deg); }} }}
.legend {{ font-size:{PX['figure']}px; color:var(--text2); margin-top:12px; }}
.legend .sep {{ margin:0 8px; color:var(--axis); }}
.pts {{ list-style:none; margin:0; padding:0; display:flex; flex-direction:column; gap:20px; }}
.pts li {{ display:flex; gap:22px; align-items:center; font-size:{PX['body'] - 2}px; line-height:1.3; }}
.bi {{ width:84px; height:84px; flex:none; border-radius:22px; background:var(--panel); border:2px solid var(--rule); display:flex; align-items:center; justify-content:center; box-shadow:var(--shadow); }}
.bi .ic {{ width:54px; height:54px; }}
.q {{ background:linear-gradient(120deg, var(--h1), var(--h2)); border-color:var(--h1); color:#fff; }}
.q .q-k {{ color:#fff; opacity:.9; }}
.q-k {{ font-size:{PX['small']}px; color:var(--navy); margin-bottom:10px; }}
.q p {{ font-size:{PX['lead']}px; line-height:1.25; margin:0; font-family:"Outfit", sans-serif; font-weight:700; }}
.def p {{ font-size:{PX['figure'] + 4}px; line-height:1.35; margin:0; }}
.cal {{ margin:4px 0 16px; }}
.cal-gauge {{ display:grid; grid-template-columns:1fr 1fr; gap:14px; }}
.cal-gauge span {{ border-radius:14px; padding:12px 16px; font-size:{PX['figure']}px; position:relative; overflow:hidden; }}
.cal-say {{ background:var(--navy); color:#fff; }}
.cal-real {{ background:var(--pillbg); color:var(--navy); border:2px solid var(--border); }}
.cal-gauge span::after {{ content:""; position:absolute; left:0; bottom:0; height:6px; width:70%; background:var(--uc); transform-origin:0 50%; transform:scaleX(0); transition:transform 900ms var(--ease) 2100ms; }}
.play .cal-gauge span::after {{ transform:none; }}

/* slide 3 */
.pipe {{ position:absolute; left:96px; right:96px; top:190px; display:grid; grid-template-columns:repeat(7, 1fr); gap:22px; }}
.ps {{ background:var(--panel); border:2px solid var(--border); border-radius:20px; box-shadow:var(--shadow); padding:20px 18px; position:relative; min-height:330px; z-index:1; }}
.ps:nth-child(-n+6)::after {{ content:""; position:absolute; right:-19px; top:44px; width:16px; height:16px; border-top:4px solid var(--h2); border-right:4px solid var(--h2); transform:rotate(45deg); }}
.ps-top {{ display:flex; align-items:center; justify-content:space-between; height:66px; }}
.ps-n {{ width:44px; height:44px; border-radius:50%; background:linear-gradient(90deg,var(--h1),var(--h2)); color:#fff; display:flex; align-items:center; justify-content:center; font-size:28px; }}
.ps-h {{ font-size:31px; color:var(--navy); margin:14px 0 8px; line-height:1.1; }}
.ps-s {{ font-size:{PX['figure']}px; color:var(--text2); line-height:1.3; }}
.tiers {{ display:flex; }}
.tiers .mk {{ width:38px; height:38px; font-size:19px; margin-right:5px; }}
.track {{ position:absolute; left:0; right:0; bottom:-26px; height:6px; border-radius:3px; background:var(--rule); overflow:hidden; }}
.pulse {{ position:absolute; top:0; left:-12%; width:12%; height:100%; border-radius:3px; background:linear-gradient(90deg, transparent, var(--uc), transparent);
  animation:flow 3.2s linear infinite; }}
@keyframes flow {{ to {{ left:100%; }} }}
.splitwrap {{ position:absolute; left:96px; right:96px; top:600px; }}
.split-k {{ display:grid; grid-template-columns:{inner}fr {N['n']['shifted']}fr; gap:4px; font-size:{PX['small']}px; color:var(--navy); font-weight:700; margin-bottom:8px; }}
.split-k span:last-child {{ padding-left:12px; }}
.bar {{ display:flex; gap:4px; height:112px; }}
.seg {{ border-radius:14px; color:#fff; padding:12px; display:flex; flex-direction:column; justify-content:center; min-width:0;
  transform:scaleX(0); transform-origin:0 50%; transition:transform 700ms var(--ease); transition-delay:calc(1200ms + var(--j) * 260ms); }}
.play .seg {{ transform:none; }}
.seg b {{ font-size:44px; line-height:1; }}
.seg span {{ font-size:{PX['figure']}px; line-height:1.15; display:flex; align-items:center; gap:6px; }}
.lock {{ width:24px; height:24px; flex:none; }}
.lock rect {{ fill:currentColor; }} .lock path {{ stroke:currentColor; stroke-width:2.6; }}
.s1 {{ background:var(--h1); }} .s2 {{ background:var(--h2); }} .s3 {{ background:var(--border); }}
.s4 {{ background:var(--panel); color:var(--navy); border:3px solid var(--navy); }}
.under {{ display:flex; gap:4px; font-size:{PX['figure']}px; color:var(--navy); font-weight:600; margin-top:8px; line-height:1.2; }}
.under div {{ padding:0 12px; min-width:0; }}
.note-s {{ font-size:{PX['figure'] + 2}px; color:var(--text2); margin:16px 0 0; line-height:1.35; }}

/* screenshots */
.g-app {{ grid-template-columns: 0.95fr 1fr; }}
.shotwrap {{ min-height:0; display:flex; justify-content:center; }}
.shot {{ display:block; max-width:100%; height:auto; border-radius:18px; box-shadow:0 14px 40px rgba(11,27,58,.22); }}
.g-app .shot {{ max-height:770px; }}
.tilt {{ perspective:1600px; }}
.tilt .shot {{ transform:rotateY(10deg) rotateX(2deg); transition:transform 1100ms var(--ease) 300ms; }}
.play .tilt .shot {{ transform:none; }}
.steps {{ margin:0; padding-left:36px; font-size:{PX['body'] - 4}px; line-height:1.32; }}
.steps li {{ margin-bottom:12px; }}
.steps b {{ font-family:"Outfit", sans-serif; color:var(--navy); }}
.meter {{ position:relative; padding:56px 6px 10px; }}
.m-bar {{ display:flex; height:40px; border-radius:20px; overflow:hidden; gap:3px; }}
.m-bar span {{ transform:scaleX(0); transform-origin:0 50%; transition:transform 600ms var(--ease); }}
.m-r {{ flex:var(--lo); background:var(--rt); transition-delay:400ms !important; }}
.m-u {{ flex:calc(var(--hi) - var(--lo)); background:var(--uc); transition-delay:650ms !important; }}
.m-g {{ flex:calc(1 - var(--hi)); background:var(--ug); transition-delay:900ms !important; }}
.play .m-bar span {{ transform:none; }}
.m-tick {{ position:absolute; top:44px; height:64px; width:0; border-left:3px dashed var(--navy); }}
.m-tick span {{ position:absolute; top:70px; left:0; transform:translateX(-50%); font-size:{PX['figure']}px; font-weight:700; color:var(--navy); font-variant-numeric:tabular-nums; }}
.needle {{ position:absolute; top:6px; left:6px; height:104px; width:6px; border-radius:3px; background:var(--navy); transform:translateX(0);
  transition:left 1500ms cubic-bezier(.6,.05,.25,1) 1200ms; }}
.play .needle {{ left:calc(var(--p) * (100% - 12px) + 6px); }}
.nv {{ position:absolute; top:-10px; left:14px; font-size:36px; color:var(--navy); white-space:nowrap; font-variant-numeric:tabular-nums; }}
.m-tiers {{ display:flex; justify-content:space-between; margin-top:56px; font-size:{PX['figure']}px; color:var(--navy); }}
.m-tiers span {{ display:flex; align-items:center; }}
.m-tiers .mk {{ width:38px; height:38px; font-size:19px; }}
.urg {{ color:var(--ug); }}
.urg .pop-in {{ transition-delay:2700ms !important; }}
.g-in {{ grid-template-columns: 0.92fr 1.08fr; top:212px; }}
.g-in .shot {{ max-height:640px; }}
.xfade {{ position:relative; align-self:flex-start; }}
.xfade .top {{ position:absolute; left:0; top:0; opacity:0; transition:opacity 700ms ease 2000ms; }}
.play .xfade .top {{ opacity:1; }}
.swap {{ position:relative; height:44px; }}
.swap span {{ position:absolute; left:0; top:0; display:flex; align-items:center; gap:10px; transition:opacity 500ms ease 2000ms; white-space:nowrap; }}
.swap .b {{ opacity:0; }}
.play .swap .a {{ opacity:0; }} .play .swap .b {{ opacity:1; }}
.sort {{ width:34px; height:34px; }}
.sort path {{ fill:none; stroke:var(--navy); stroke-width:3.5; stroke-linecap:round; stroke-linejoin:round; }}

/* results */
.g-res {{ grid-template-columns: 0.95fr 1fr; }}
.tiles {{ display:grid; grid-template-columns:1fr 1fr; gap:24px; }}
.tile {{ background:var(--panel); border:2px solid var(--border); border-radius:var(--rad); box-shadow:var(--shadow); padding:20px 26px 22px; }}
.tile-k {{ font-size:{PX['figure']}px; color:var(--text2); display:flex; align-items:center; gap:10px; font-weight:600; white-space:nowrap; }}
.tile-k .nn {{ margin-left:auto; color:var(--navy); }}
.sw {{ width:18px; height:18px; border-radius:50%; display:inline-block; flex:none; }}
.tile-v {{ font-size:{PX['tile']}px; color:var(--navy); line-height:1.05; margin:6px 0 4px; }}
.tile-s {{ font-size:{PX['figure']}px; color:var(--text2); white-space:nowrap; }}
.auc-bar {{ margin-top:14px; height:12px; border-radius:6px; background:var(--rule); position:relative; overflow:hidden; }}
.auc-bar span {{ position:absolute; inset:0; background:var(--c); border-radius:6px; transform-origin:0 50%; transform:scaleX(0); transition:transform 1400ms cubic-bezier(.2,.8,.2,1) 450ms; }}
.play .auc-bar span {{ transform:scaleX(var(--a)); }}
.chartcard svg {{ display:block; width:100%; height:auto; }}
.verdict {{ font-size:{PX['figure']}px; color:var(--text); display:flex; align-items:center; gap:14px; margin-top:4px; }}
svg text {{ font-family:{body}; fill:var(--text2); }}
svg .ax {{ font-size:34px; }}
svg .lab {{ font-size:36px; fill:var(--text); }}
svg .strong {{ font-weight:700; fill:var(--navy); }}
svg .soft {{ fill:var(--border); font-weight:700; }}
svg .grid {{ stroke:var(--rule); stroke-width:2; }}
svg .zero {{ stroke:var(--axis); stroke-width:3; }}
svg .lead {{ stroke:var(--navy); stroke-width:2; }}
svg .ci {{ stroke:var(--c); stroke-width:8; stroke-linecap:round; }}
svg .pt {{ fill:var(--c); stroke:var(--panel); stroke-width:3; }}
svg .ciglow {{ fill:var(--pillbg); }}
svg .band {{ fill:var(--pillbg); }}
svg .better {{ fill:var(--even); }}
svg .ciband {{ fill:var(--h3); fill-opacity:.22; }}
svg .curve {{ stroke:var(--navy); stroke-width:5; stroke-linejoin:round; }}
svg .dot {{ fill:var(--navy); stroke:var(--panel); stroke-width:2; }}
svg .be {{ stroke:var(--uc); stroke-width:5; }}
svg .ring {{ fill:var(--panel); stroke:var(--navy); stroke-width:5; }}

/* queue */
.g-q {{ grid-template-columns: 0.82fr 1fr; }}
.lane-k {{ font-size:{PX['figure']}px; color:var(--text2); margin:14px 0 6px; display:flex; align-items:center; gap:10px; }}
.lane.ai .mv {{ position:absolute; left:0; top:9px; transform:translateX(calc(var(--from) * 78px));
  transition:transform var(--q) cubic-bezier(.6,.05,.2,1); transition-delay:calc(900ms + var(--j) * 40ms); }}
.play .lane.ai .mv {{ transform:translateX(calc(var(--to) * 78px)); }}
.lane.ai .tk.b {{ box-shadow:0 0 0 0 var(--uc); transition:transform var(--q) cubic-bezier(.6,.05,.2,1) calc(900ms + var(--j) * 40ms), box-shadow 600ms ease 3600ms; }}
.play .lane.ai .tk.b {{ box-shadow:0 0 0 6px var(--uc); }}
.sortchip .sort {{ width:30px; height:30px; }}
.chips {{ display:flex; flex-wrap:wrap; gap:10px; margin:2px 0 14px; }}
.chips span {{ background:var(--pillbg); border:2px solid var(--pillb); border-radius:999px; padding:4px 16px; font-size:{PX['figure']}px; color:var(--navy); }}
.sim p b {{ color:var(--navy); }}

/* findings */
.fgrid {{ position:absolute; left:96px; right:96px; top:166px; display:grid; grid-template-columns:1fr 1fr; gap:20px; }}
.fcard {{ padding:16px 28px 18px; }}
.fh {{ display:flex; align-items:center; gap:14px; }}
.sym {{ width:44px; height:44px; border-radius:50%; background:var(--navy); color:#fff; display:inline-flex; align-items:center; justify-content:center; font-size:24px; font-family:{sym}; font-weight:700; }}
.ft {{ font-size:32px; color:var(--navy); margin:6px 0 4px; }}
.fcard p {{ margin:0; font-size:{PX['figure']}px; line-height:1.3; }}
.h3bars {{ display:flex; flex-direction:column; gap:4px; margin-top:6px; }}
.hb {{ display:grid; grid-template-columns:200px 1fr 130px; align-items:center; gap:12px; font-size:{PX['figure']}px; }}
.hb-bar {{ height:26px; border-radius:6px; background:var(--h2); transform-origin:0 50%; transform:scaleX(0); width:calc(var(--w) * 100%);
  transition:transform 900ms var(--ease); transition-delay:calc(1500ms + var(--j) * 250ms); }}
.hb:last-child .hb-bar {{ background:var(--axis); }}
.play .hb-bar {{ transform:none; }}
.hb b {{ color:var(--navy); text-align:right; font-variant-numeric:tabular-nums; }}
.frow {{ position:absolute; left:96px; right:96px; bottom:96px; display:grid; grid-template-columns:1fr 1.25fr; gap:20px; align-items:stretch; }}
.rev {{ display:flex; align-items:center; gap:18px; font-size:{PX['figure'] + 2}px; color:var(--navy); font-weight:600; padding:16px 26px; }}
.badge {{ width:46px; height:46px; flex:none; border-radius:50%; border:3px solid var(--border); color:var(--border); display:inline-flex; align-items:center; justify-content:center; font-family:{sym}; font-size:22px; }}
.frow .note {{ display:flex; align-items:center; }}

/* end */
.g-end {{ grid-template-columns: 1.3fr 0.7fr; bottom:250px; }}
.take {{ margin:0; padding:0; list-style:none; display:flex; flex-direction:column; gap:26px; }}
.take li {{ display:flex; gap:24px; align-items:flex-start; font-size:{PX['body'] - 2}px; line-height:1.3; }}
.ti {{ width:96px; height:96px; flex:none; border-radius:26px; background:var(--panel); border:2px solid var(--border); display:flex; align-items:center; justify-content:center; box-shadow:var(--shadow); }}
.take b {{ display:block; color:var(--navy); font-size:{PX['lead']}px; margin-bottom:4px; }}
.qrcard {{ display:flex; flex-direction:column; align-items:center; text-align:center; gap:10px; padding:24px; align-self:start; }}
.qr {{ width:320px; height:320px; display:block; }}
.ql {{ font-size:{PX['small']}px; color:var(--navy); }}
.url {{ font-size:{PX['figure']}px; color:var(--text2); text-decoration:none; line-height:1.3; }}
.ecgend {{ position:absolute; left:96px; right:96px; bottom:200px; }}
.endrow {{ position:absolute; left:96px; right:96px; bottom:86px; display:flex; align-items:center; justify-content:space-between; gap:30px; }}
.thanks {{ font-size:{PX['lead'] + 8}px; color:var(--navy); margin:0; text-align:right; line-height:1.1; }}
.thanks span {{ display:block; font-family:{body}; font-weight:600; font-size:{PX['small']}px; color:var(--text2); margin-top:6px; }}

/* speaker notes */
#notes {{ position:fixed; left:0; right:0; bottom:0; max-height:38vh; overflow:auto; background:rgba(11,27,58,.96); color:#fff;
  font:22px/1.5 {body}; padding:18px 28px; z-index:10; display:none; }}
#notes.on {{ display:block; }}
#notes b {{ font-family:"Outfit", sans-serif; }}

/* reduced motion, ?static and screenshots: no movement, every slide shows its final state at once */
@media (prefers-reduced-motion: reduce) {{
  .slide, .slide *, .slide *::before, .slide *::after {{ transition:none !important; animation:none !important; }}
}}
.static .slide, .static .slide *, .static .slide *::before, .static .slide *::after {{ transition:none !important; animation:none !important; }}
.noloop .loop, .noloop .clock .hand, .noloop .pulse {{ animation:none !important; }}

/* print: one slide per page, final state */
@page {{ size:{W}px {H}px; margin:0; }}
@media print {{
  html, body {{ height:auto; overflow:visible; background:#fff; }}
  #deck {{ position:static; }}
  #notes {{ display:none !important; }}
  .slide {{ position:relative; left:auto; top:auto; margin:0; transform:none; opacity:1; visibility:visible; break-after:page; page-break-after:always; }}
  .slide, .slide * {{ transition:none !important; animation:none !important; }}
  .slide .rv, .slide .arr, .slide .seg, .slide .tilt .shot, .slide .pop-in {{ opacity:1; transform:none; }}
  .slide .draw {{ stroke-dashoffset:0; }}
  .slide .grow-l, .slide .grow-r, .slide .pop, .slide .drift, .slide .drop, .slide .stamp {{ opacity:1; transform:none; }}
  .slide .m-bar span, .slide .auc-bar span {{ transform:none; }} .slide .auc-bar span {{ transform:scaleX(var(--a)); }}
  .slide .hb-bar, .slide .cal-gauge span::after {{ transform:none; }}
  .slide .needle {{ left:calc(var(--p) * (100% - 12px) + 6px); }}
  .slide .xfade .top {{ opacity:1; }} .slide .swap .a {{ opacity:0; }} .slide .swap .b {{ opacity:1; }}
  .slide .lane.ai .mv {{ transform:translateX(calc(var(--to) * 78px)); }}
  .slide .lane.ai .tk.b {{ box-shadow:0 0 0 6px var(--uc); }}
}}
"""


JS = r"""
(function(){
  const slides=[...document.querySelectorAll('.slide')];
  const notes=document.getElementById('notes');
  const params=new URLSearchParams(location.search);
  const reduce=window.matchMedia('(prefers-reduced-motion: reduce)').matches || params.has('static');
  if(reduce) document.documentElement.classList.add('static');
  if(params.has('noloop')) document.documentElement.classList.add('noloop');
  let cur=0;
  function fit(){const s=Math.min(innerWidth/W,innerHeight/H);document.documentElement.style.setProperty('--s',s);}
  function count(el){
    const final=el.dataset.final||el.textContent, to=parseFloat(el.dataset.count), dec=+el.dataset.dec, t0=performance.now()+CDELAY;
    el.dataset.final=final; el.textContent=(0).toFixed(dec);
    function step(t){const p=Math.max(0,Math.min(1,(t-t0)/CNT)), e=1-Math.pow(1-p,3);
      el.textContent=p<1?(to*e).toFixed(dec):final; if(p<1) requestAnimationFrame(step);}
    requestAnimationFrame(step);
  }
  function show(i){
    i=Math.max(0,Math.min(slides.length-1,i));
    slides.forEach((s,k)=>{ if(k!==i){s.classList.remove('active','play'); s.querySelectorAll('[data-final]').forEach(e=>e.textContent=e.dataset.final);} });
    const s=slides[i]; cur=i; s.classList.add('active');
    void s.offsetWidth;
    requestAnimationFrame(()=>requestAnimationFrame(()=>{ s.classList.add('play'); if(!reduce) s.querySelectorAll('[data-count]').forEach(count); }));
    notes.innerHTML='<b>Slide '+(i+1)+' of '+slides.length+'.</b> '+s.dataset.notes;
    if(location.hash!=='#'+(i+1)) history.replaceState(null,'','#'+(i+1));
  }
  addEventListener('keydown',e=>{
    const k=e.key;
    if(['ArrowRight','ArrowDown','PageDown',' ','Enter'].includes(k)){e.preventDefault();show(cur+1);}
    else if(['ArrowLeft','ArrowUp','PageUp','Backspace'].includes(k)){e.preventDefault();show(cur-1);}
    else if(k==='Home') show(0); else if(k==='End') show(slides.length-1);
    else if(k==='n'||k==='N') notes.classList.toggle('on');
    else if(k==='r'||k==='R') show(cur);
    else if(k==='f'||k==='F'){ if(document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen&&document.documentElement.requestFullscreen(); }
  });
  addEventListener('click',e=>{ if(e.target.closest('a,#notes')) return; show(cur + (e.clientX < innerWidth*0.25 ? -1 : 1)); });
  addEventListener('resize',fit);
  window.deck={show, get cur(){return cur}, count:slides.length};
  fit(); show((parseInt(location.hash.slice(1))||1)-1);
})();
"""


def build():
    ICONS["reader"] = ('<svg class="ic" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="20" r="11" class="i1"/>'
                       '<path d="M12 58c2-12 10-18 20-18s18 6 20 18" class="i1"/></svg>')
    ICONS["sort"] = '<svg class="sort" viewBox="0 0 32 32" aria-hidden="true"><path d="M9 6v20M4 21l5 5 5-5M23 26V6M18 11l5-5 5 5"/></svg>'
    cr = make_crops()
    S = slides(cr)
    W, H = K["stage"]["width"], K["stage"]["height"]
    js = f"const W={W},H={H},CNT={A['count']},CDELAY=350;" + JS
    sec = "\n".join(
        f'<section class="slide {s["cls"]}" aria-roledescription="slide" aria-label="Slide {i + 1} of {len(S)}" data-notes="{escape(s["notes"])}">{s["body"]}</section>'
        for i, s in enumerate(S))
    html = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Calibration Drift in AI Head-CT Triage · {escape(K['code'])}</title>
<style>{css()}</style></head>
<body><main id="deck">{sec}</main>
<div id="notes" aria-live="polite"></div>
<script>{js}</script></body></html>"""
    out = ROOT / K["out_html"]
    out.write_text(html, encoding="utf-8")
    secs = K["seconds_per_slide"]
    (DECK / "speaker_notes.md").write_text(
        f"# Speaker notes\n\nTarget: about {sum(secs) / 60:.1f} minutes ({sum(secs)} s). Keys: arrows or space to move, N notes, F full screen, R replay a slide's animation.\n\n" +
        "\n\n".join(f"## Slide {i + 1} ({secs[i]} s)\n\n{s['notes']}" for i, s in enumerate(S)) + "\n", encoding="utf-8")
    write_numbers()
    print("wrote", out, f"{out.stat().st_size / 1e6:.1f} MB", len(LEDGER), "numbers")


def write_numbers():
    head = ("# NUMBERS.md: every number in the deck\n\n"
            "Written by `deck/build/build_deck.py` from the files below. Minutes from the simulator are shown to 1 decimal, "
            "the project's rounding everywhere (see reports/poster_numbers.csv). Values in brackets are 95% confidence intervals. "
            "Numbers inside app screenshots are app output for saved validation studies (illustrative, not results).\n\n"
            "| Slide | Number | Value shown | Source file | Location in file |\n|---|---|---|---|---|\n")
    body = "\n".join(f"| {r['slide']} | {r['what']} | {r['shown']} | {r['source']} | {r['location']} |" for r in LEDGER)
    (DECK / "NUMBERS.md").write_text(head + body + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
