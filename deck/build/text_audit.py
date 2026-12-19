"""Text audit of deck/index.html: banned words, dashes, 'not X but Y', and every number must appear in NUMBERS.md.
Reads only the built deck and NUMBERS.md. Run: python deck/build/text_audit.py"""
import re, sys, html, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
doc = (ROOT / "deck" / "index.html").read_text(encoding="utf-8")
doc_nb = re.sub(r"data:[a-z/+\-]+;base64,[A-Za-z0-9+/=]+", "", doc)          # drop embedded images and the font
notes = re.findall(r'data-notes="([^"]*)"', doc_nb)
body = re.sub(r'data-notes="[^"]*"', "", doc_nb)
body = re.sub(r"<style.*?</style>|<script.*?</script>", " ", body, flags=re.S)
aria = re.findall(r'aria-label="([^"]*)"', body)
text = html.unescape(re.sub(r"<[^>]+>", " ", body))
notes = [html.unescape(n) for n in notes]
allt = text + "\n" + "\n".join(notes) + "\n" + "\n".join(html.unescape(a) for a in aria)
norm = allt.replace("−", "-")
out = {}
banned = ["detects", "detect ", "diagnoses", "diagnose", "clinical benefit", "cross-center", "cross-centre", "delve", "pivotal", "testament", "landscape", "robust"]
out["banned"] = [b for b in banned if re.search(re.escape(b), norm, re.I)]
out["dashes"] = [m.group(0) for m in re.finditer(r".{12}[—–].{12}", allt)]
out["not_x_but_y"] = [m.group(0) for m in re.finditer(r"[^.]*\bnot\b[^.]*\bbut\b[^.]*\.|[^.]*\bnot (?:just|only|merely)\b[^.]*\.|[^.]*\brather than\b[^.]*\.", norm, re.I)]
nums = (ROOT / "deck" / "NUMBERS.md").read_text(encoding="utf-8").replace("−", "-")
known = set(re.findall(r"\d+(?:\.\d+)?", nums))
used = set(re.findall(r"(?<![\w.])\d+(?:\.\d+)?", norm))
# ignore slide counters like 3 / 9 and the ENBM-13 code
ignore = {"13", "1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "0"}
out["numbers_not_in_NUMBERS_md"] = sorted(u for u in used - known if u not in ignore)
out["small_numbers_seen"] = sorted(u for u in used & ignore)
print(json.dumps(out, indent=1, ensure_ascii=False))
(ROOT / "deck" / "build" / "text_audit.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
