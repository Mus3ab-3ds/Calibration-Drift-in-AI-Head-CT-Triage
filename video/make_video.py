"""Assemble the explainer video: offline Windows voice + slides + recorded app footage -> MP4 (and captions .srt).

Steps: 1 voice each scene (System.Speech) -> wav   2 caption overlays (PIL)   3 one clip per picture (ffmpeg: slow drift on slides,
scrolling on tall app frames, fades)   4 concatenate   5 mux with the voice track.
Run:  python video/make_video.py        (needs video/frames/app from video/capture_app.py, and presentation/preview_html)
"""
import re
import subprocess
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / ".pydeps"), str(ROOT / ".pydeps_video"), str(Path(__file__).resolve().parent)]

import imageio_ffmpeg
import yaml
from PIL import Image, ImageDraw, ImageFont

from script import SCENES

CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
V, G = CFG["video"], CFG["design"]
C = G["colors"]
W, H, FPS = V["width"], V["height"], V["fps"]
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
WORK = ROOT / "video" / "work"
SLIDES = ROOT / CFG["presentation"]["html"]["preview_dir"]
APP = ROOT / "video" / "frames" / "app"
FONT = str(ROOT / G["fonts"]["heading_file"])
CAP_PX, FADE_S, DRIFT = 40, 0.35, 0.06   # caption size, fade length, slide drift (fraction)
for d in ("wav", "caps", "clips"):
    (WORK / d).mkdir(parents=True, exist_ok=True)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd[:6])) + "\n" + r.stderr[-800:])


def hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def voice(scene):
    """Read the scene's text to a wav with the offline Windows voice."""
    txt = WORK / "wav" / f"{scene['id']}.txt"
    wav = WORK / "wav" / f"{scene['id']}.wav"
    txt.write_text(scene["text"], encoding="utf-8")
    ps = (f"Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.SelectVoice('{V['voice']}'); "
          f"$s.Rate={V['voice_rate']}; $s.SetOutputToWaveFile('{wav}'); $s.Speak([IO.File]::ReadAllText('{txt}',[Text.Encoding]::UTF8)); $s.Dispose()")
    run(["powershell", "-NoProfile", "-Command", ps])
    return wav


def wav_seconds(p):
    with wave.open(str(p)) as w:
        return w.getnframes() / w.getframerate()


def caption_png(text, name):
    """Transparent overlay with a caption bar at the bottom."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(FONT, CAP_PX)
    tw = d.textlength(text, font=f)
    x0, y0 = (W - tw) / 2 - 40, H - 150
    d.rounded_rectangle((x0, y0, x0 + tw + 80, y0 + CAP_PX + 44), radius=22, fill=hex_rgb(C["navy"]) + (235,), outline=hex_rgb(C["note_bar"]) + (255,), width=4)
    d.text((x0 + 40, y0 + 18), text, font=f, fill=hex_rgb(C["on_dark"]))
    p = WORK / "caps" / f"{name}.png"
    img.save(p)
    return p


def clip(kind, src, dur, cap, out):
    """One picture, shown for `dur` seconds: slides drift slowly, tall app frames scroll, then fades."""
    im = Image.open(src)
    inputs = ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(src)]
    if cap:
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{dur:.3f}", "-i", str(cap)]
    bg = C["page_bg_2"].lstrip("#")
    if kind == "slide":
        zoom = 1 + DRIFT
        vf = (f"scale={int(W * zoom)}:{int(H * zoom)},crop={W}:{H}:'(iw-{W})*t/{dur:.3f}':'(ih-{H})*0.5*t/{dur:.3f}',setsar=1,format=yuv420p")
    else:
        h_fit = int(im.height * W / im.width)
        if h_fit > H * 1.05:   # tall frame: scroll from top to bottom
            vf = f"scale={W}:-2,crop={W}:{H}:0:'(ih-{H})*min(1,t/{max(dur - 0.6, 0.5):.3f})',setsar=1,format=yuv420p"
        else:                  # fits: centre it on the page colour
            vf = f"scale={W}:-2,pad={W}:{H}:0:(oh-ih)/2:color=0x{bg},setsar=1,format=yuv420p"
    fade = f"fade=t=in:st=0:d={FADE_S},fade=t=out:st={max(dur - FADE_S, 0):.3f}:d={FADE_S}"
    if cap:
        fc = f"[0:v]{vf}[a];[1:v]format=rgba[c];[a][c]overlay=0:0,{fade}[v]"
    else:
        fc = f"[0:v]{vf},{fade}[v]"
    run([FFMPEG, "-y", *inputs, "-filter_complex", fc, "-map", "[v]", "-r", str(FPS), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(out)])


def main():
    clips, audio_parts, srt, t = [], [], [], 0.0
    sil = lambda s: b"\x00\x00" * int(22050 * s)   # silence, 16-bit mono at the voice's 22.05 kHz
    for si, sc in enumerate(SCENES, 1):
        wav = voice(sc)
        a = wav_seconds(wav) + V["pause_s"]
        pics = sc["pictures"]
        per = a / len(pics)
        print(f"scene {si:2d} {sc['id']:12s} {a:6.1f}s  {len(pics)} picture(s)", flush=True)
        for pi, (kind, ref, cap) in enumerate(pics):
            src = SLIDES / f"slide_{ref:02d}.png" if kind == "slide" else APP / f"{ref}.png"
            capfile = caption_png(cap, f"{sc['id']}_{pi}") if cap else None
            out = WORK / "clips" / f"{si:02d}_{pi}.mp4"
            clip(kind, src, per, capfile, out)
            clips.append(out)
        audio_parts.append((wav, V["pause_s"]))
        # captions file: split the narration into sentences, timed in proportion to their length
        sents = [s.strip() for s in re.split(r"(?<=[.?!])\s+", sc["text"]) if s.strip()]
        total = sum(len(s) for s in sents)
        tt = t
        for s in sents:
            d = (a - V["pause_s"]) * len(s) / total
            srt.append((tt, tt + d, s))
            tt += d
        t += a
    # voice track
    with wave.open(str(WORK / "voice.wav"), "wb") as out:
        params = None
        for wavp, pause in audio_parts:
            with wave.open(str(wavp)) as w:
                if params is None:
                    params = w.getparams()
                    out.setparams(params)
                out.writeframes(w.readframes(w.getnframes()))
                out.writeframes(b"\x00" * (params.sampwidth * params.nchannels * int(params.framerate * pause)))
    (WORK / "clips.txt").write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "clips.txt"), "-c", "copy", str(WORK / "video_only.mp4")])
    out = ROOT / V["out"]
    run([FFMPEG, "-y", "-i", str(WORK / "video_only.mp4"), "-i", str(WORK / "voice.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", str(out)])
    ts = lambda x: f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{x % 60:06.3f}".replace(".", ",")
    out.with_suffix(".srt").write_text("\n".join(f"{i}\n{ts(a)} --> {ts(b)}\n{s}\n" for i, (a, b, s) in enumerate(srt, 1)), encoding="utf-8")
    print("saved", out.relative_to(ROOT), f"{out.stat().st_size / 1e6:.1f} MB,", f"{t / 60:.1f} min")


if __name__ == "__main__":
    main()
