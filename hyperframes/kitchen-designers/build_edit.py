#!/usr/bin/env python3
"""Assemble the "kitchen designers" ad, with J and L cuts.

    python3 prep_clips.py <camera originals> <luts>   # once: trim, grade, level
    python3 build_edit.py

The hook is the iPhone selfie (as shot). It cuts on the selfie's whip-down to
C3526, where the Sony still sees the phone held up, and the phone drops as the
body starts, so it reads as having just filmed the hook.

Writes index.html (picture cuts, separate dialogue audio, punch-ins) and
compositions/*.html (hook card, captions, stat chips, CTA). Then:

    hyperframes check --safe-zone reels
    hyperframes render --output out/ad-<variant>.mp4

How the cuts work: every clip is split into a muted <video> and an <audio> of
the same file. Audio is laid end to end with a fixed breath (GAP) between lines
and short crossfades of room tone. Each picture cut is then moved off the audio
join on purpose:
  L  the next shot appears early, under the end of the current line
  J  the next line starts under the current shot, then the picture follows
  cut  the picture changes in the gap, amount after the last word
Each move is clamped to the footage that exists (a J needs tail after the last
word, an L needs pre-roll before the first), and the script prints what it got.

Word timings: assets/words/<clip>.json, from
    NODE_USE_ENV_PROXY=1 hyperframes transcribe assets/clips/<clip>.mp4 --engine parakeet
Text is sized from TheBoldFont's real metrics (Pillow), so nothing depends on
font loading at render time. Re-running overwrites the HTML.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parent
FONT_FILE = ROOT / "assets/fonts/theboldfont.ttf"
FPS = 30
BRAND = "#FFE800"
ON_BRAND = "#000000"

PRE = 0.10    # audio kept before a line's first word
POST = 0.12   # audio kept after a line's last word
GAP = 0.14    # breath between one line's last word and the next line's first

from prep_clips import MARGIN, TAKES  # noqa: E402  (which take of each clip, set in prep_clips.py)


def take_range(clip):
    """The take's (first, end) word indexes in the trimmed clip's assets/words/<clip>.json."""
    full = json.loads((ROOT / "assets/words/full" / f"{clip}.json").read_text())
    a, b = TAKES[clip]
    t0 = full[a]["start"] - max(0.0, full[a]["start"] - MARGIN)
    trimmed = json.loads((ROOT / "assets/words" / f"{clip}.json").read_text())
    first = next(i for i, x in enumerate(trimmed) if abs(x["start"] - t0) < 0.01 and x["text"] == full[a]["text"])
    return (first, first + (b - a))


# words: (first, end) word indexes in assets/words/<clip>.json, end exclusive.
# seam: how the previous clip hands over to this one ("L"/"J"/"cut", seconds).
HOOKS = {
    "kitchen": dict(clip="hook", lines=["KITCHEN DESIGNERS", "YOUR BEST LEADS AREN'T", "SEARCHING FOR YOU YET"],
                    captions_from=None, seam=("cut", 0.55), zoom=(1.00, 1.04), card_top=300),  # cut on the selfie whip-down
}

BODY = [
    # phone still up when the picture cuts, drops as he starts talking
    dict(clip="C3526", words=take_range("C3526"), zoom=(1.00, 1.04), gap=0.88),  # They're scrolling at night...
    dict(clip="C3528", words=take_range("C3528"), zoom=(1.06, 1.09), seam=("L", 0.25)),  # ...one of three quotes.
    dict(clip="C3529", words=take_range("C3529"), zoom=(1.00, 1.03), punch=(6, 1.10), seam=("J", 0.30)),  # I'm Philip... fifty
    dict(clip="C3530", words=take_range("C3530"), zoom=(1.08, 1.11), seam=("L", 0.25)),  # We help turn your finished kitchens...
    dict(clip="C3531", words=take_range("C3531"), zoom=(1.00, 1.03), punch=(9, 1.10), seam=("J", 0.25)),  # ...already trust
    dict(clip="C3533", words=take_range("C3533"), zoom=(1.06, 1.09), seam=("L", 0.30)),  # We build it with you...
    dict(clip="C3534", words=take_range("C3534"), zoom=(1.00, 1.03), punch=(13, 1.10), seam=("J", 0.25)),  # ...word kitchen
]
FREEZE = 1.0  # seconds holding the last frame under the CTA card

# id, clip, word index in that take that triggers it, text, alignment (held to the end of that shot)
STATS = [
    ("stat3", "C3528", 12, "1 OF 3 QUOTES", "center"),
    ("stat50", "C3529", 6, "50+ LOCAL BUSINESSES", "center"),
    ("statret", "C3533", 22, "NO AGENCY RETAINER", "center"),
]
CTA_WORD = "KITCHEN"

DISPLAY = {"ninety": "90", "fifty": "50", "seven": "7", "phillip": "PHILIP", "kitchen's": "KITCHENS"}
MAX_WORDS = 3
PAUSE_BREAK = 0.2
# Never end a caption group on one of these (or on a number): carry it forward.
WEAK = {"the", "a", "an", "and", "or", "to", "in", "of", "for", "with", "is", "your", "my",
        "on", "at", "from", "than", "more", "this", "i'll", "we'll", "you'll", "you've",
        "you're", "we've", "by", "been"}

# Layout, px on the 1080x1920 canvas. Instagram Reels keeps x 65-1015, y 269-1248 clear.
TEXT_BOX_LEFT, TEXT_BOX_WIDTH = 80, 920
LOWER_BOTTOM = 1236
CAPTION_MAX, CAPTION_MIN, CAPTION_POP = 108, 60, 1.14
STROKE = 18

_METRIC = ImageFont.truetype(str(FONT_FILE), 100)


def text_width(text, size):
    return _METRIC.getlength(text) * size / 100.0


def fit(text, max_width, base, minimum):
    size = base
    while size > minimum and text_width(text, size) > max_width:
        size -= 2
    return size


def secs(x):
    """Seconds -> attribute string, rounded DOWN so nothing starts after its frame is sampled."""
    return f"{math.floor(x * 1e6) / 1e6:.6f}".rstrip("0").rstrip(".")


def f(frames):
    return secs(frames / FPS)


def fr(sec):
    return int(round(sec * FPS))


def probe(path, stream):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", f"{stream}:0", "-show_entries", "stream=duration",
         "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout.strip()
    return float(out)


def load_words(clip):
    data = json.loads((ROOT / "assets/words" / f"{clip}.json").read_text())
    words = data if isinstance(data, list) else data["words"]
    return tighten_ends(clip, words)


def tighten_ends(clip, words):
    """The transcriber stretches a word before a pause up to the next word.
    Pull each word's end back to where the voice actually stops (10 ms RMS
    frames above the clip's noise floor + 15 dB), so pauses read as pauses."""
    import numpy as np
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ROOT / "assets/clips" / f"{clip}.mp4"), "-vn",
                          "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True, check=True).stdout
    x = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
    hop = 160  # 10 ms
    n = len(x) // hop
    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    loud = db > np.percentile(db, 10) + 15
    out = []
    for w in words:
        a, b = int(w["start"] * 100), int(w["end"] * 100)
        hits = np.nonzero(loud[a:b])[0]
        end = w["end"] if len(hits) == 0 else min(w["end"], (a + hits[-1]) / 100 + 0.06)
        out.append(dict(w, end=max(end, w["start"] + 0.08)))
    return out


def disp(text):
    core = text.strip(".,?!")
    return DISPLAY.get(core.lower(), core).upper()


variant = sys.argv[1] if len(sys.argv) > 1 else "kitchen"
if variant not in HOOKS:
    sys.exit(f"unknown variant {variant!r}; pick one of {', '.join(HOOKS)}")
hook = HOOKS[variant]
SEGS = [dict(clip=hook["clip"], zoom=hook["zoom"], captions_from=hook["captions_from"])]
SEGS += [dict(s) for s in BODY]
SEGS[1]["seam"] = hook["seam"]

# ---- audio: lay lines end to end ----------------------------------------------------
for k, s in enumerate(SEGS):
    mp4 = ROOT / "assets/clips" / f"{s['clip']}.mp4"
    m4a = ROOT / "assets/clips" / f"{s['clip']}.m4a"
    if not m4a.exists():
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(mp4), "-vn", "-c:a", "copy", str(m4a)], check=True)
    allw = load_words(s["clip"])
    w0, w1 = s.get("words", (0, None))
    w1 = len(allw) if w1 is None else w1
    sel = allw[w0:w1]
    s["vlen"], s["alen"] = probe(mp4, "v"), probe(m4a, "a")
    s["fw"], s["lw"] = sel[0]["start"], sel[-1]["end"]
    a_in = max(0.0, s["fw"] - PRE)
    if w0 > 0:  # skip an earlier take's last word, but never cut into this take's first word
        a_in = max(a_in, min(allw[w0 - 1]["end"] + 0.03, s["fw"] - 0.05))
    a_out = min(s["alen"] - 0.02, s["lw"] + POST)
    s["a_cap"] = s["alen"] - 0.02  # furthest the audio may run before the next unused word
    if w1 < len(allw):
        a_out = min(a_out, allw[w1]["start"] - 0.03)
        s["a_cap"] = allw[w1]["start"] - 0.03
    s["a_in"], s["a_out"], s["sel"] = a_in, a_out, sel
    if k == 0:
        s["O"] = -a_in  # timeline = media + O
    else:
        p = SEGS[k - 1]
        s["O"] = p["lw"] + p["O"] + s.get("gap", GAP) - s["fw"]
        # Room tone must overlap the previous line's, or the join drops to dead silence.
        floor_in = min(allw[w0 - 1]["end"] + 0.03, s["fw"] - 0.05) if w0 > 0 else 0.0
        want_in = (p["a_out"] + p["O"] - 0.08) - s["O"]
        if a_in > want_in:
            s["a_in"] = a_in = max(want_in, floor_in)
        # Still no overlap: carry the previous line's room tone forward instead.
        if a_in + s["O"] > p["a_out"] + p["O"] - 0.06:
            p["a_out"] = min(a_in + s["O"] + 0.08 - p["O"], p["a_cap"])

# ---- picture: move each cut off the audio join ---------------------------------------
V = [0]
seam_report = []
for k in range(1, len(SEGS)):
    p, s = SEGS[k - 1], SEGS[k]
    kind, amt = s["seam"]
    lw_t, fw_t = p["lw"] + p["O"], s["fw"] + s["O"]
    want = {"L": lw_t - amt, "J": fw_t + amt, "cut": lw_t + amt}[kind]
    lo = max(math.ceil((s["O"] + 0.001) * FPS), V[-1] + 12)      # incoming media >= 0
    hi = math.floor((p["O"] + p["vlen"] - 1 / FPS) * FPS)        # outgoing media still exists
    v = min(max(fr(want), lo), hi)
    V.append(v)
    got = (lw_t - v / FPS) if kind == "L" else (v / FPS - fw_t) if kind == "J" else (v / FPS - lw_t)
    seam_report.append(f"{p['clip']}->{s['clip']} {kind} wanted {amt:.2f}s got {got:+.2f}s")
last = SEGS[-1]
v_end = math.floor((last["O"] + min(last["vlen"] - 1 / FPS, last["lw"] + 0.15)) * FPS)
V.append(v_end)
freeze_start = v_end
TOTAL = v_end + fr(FREEZE)
freeze_media = (v_end - 1) / FPS - last["O"]
freeze_img = ROOT / "assets/clips" / f"{last['clip']}-freeze.jpg"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{freeze_media:.3f}", "-i",
                str(ROOT / "assets/clips" / f"{last['clip']}.mp4"), "-frames:v", "1", "-q:v", "2",
                str(freeze_img)], check=True)

for k, s in enumerate(SEGS):
    s["words"] = [dict(text=w["text"], s=fr(w["start"] + s["O"]), e=fr(w["end"] + s["O"]), cut=k)
                  for w in s["sel"]]
    s["v0"], s["v1"] = V[k], V[k + 1]


def seg_of(clip):
    return next(k for k, s in enumerate(SEGS) if s["clip"] == clip)


FONT_FACE = '@font-face { font-family: "TheBoldFont"; src: url("assets/fonts/theboldfont.ttf"); }'

# ---- captions -----------------------------------------------------------------------
cta_start = SEGS[-1]["words"][0]["s"] - 1
cap_words = []
for k, s in enumerate(SEGS[:-1]):  # the CTA card carries the last clip
    if k == 0:
        cf = s["captions_from"]
        cap_words += [] if cf is None else s["words"][cf:]
    else:
        cap_words += s["words"]

groups, cur = [], []
for i, w in enumerate(cap_words):
    cur.append(w)
    nxt = cap_words[i + 1] if i + 1 < len(cap_words) else None
    ends_sentence = w["text"][-1] in ".,?!"
    if (nxt is None or len(cur) >= MAX_WORDS or ends_sentence or nxt["cut"] != w["cut"]
            or (nxt["s"] - w["e"]) / FPS >= PAUSE_BREAK):
        carry = []
        core = w["text"].strip(".,?!").lower()
        if (nxt is not None and nxt["cut"] == w["cut"] and not ends_sentence and len(cur) > 1
                and (core in WEAK or core in DISPLAY)):
            carry = [cur.pop()]
        groups.append(cur)
        cur = carry

gdefs = []
for gi, g in enumerate(groups):
    s = g[0]["s"]
    e = g[-1]["e"] + fr(0.3)
    if gi + 1 < len(groups):
        e = min(e, groups[gi + 1][0]["s"])
    # Clear at the first picture cut after the last word, so a finished line never sits on the next shot.
    later_cuts = [v for v in V[1:] if v >= g[-1]["e"]]
    if later_cuts:
        e = min(e, later_cuts[0])
    e = max(min(e, cta_start), g[-1]["e"])
    text = " ".join(disp(w["text"]) for w in g)
    size = CAPTION_MAX
    while size > CAPTION_MIN and (text_width(text, size) + 0.14 * size * len(g)) * CAPTION_POP > TEXT_BOX_WIDTH - 40 - STROKE:
        size -= 2
    top = bool(hook.get("top_captions_on_hook")) and s < V[1]
    gdefs.append(dict(words=g, s=s, e=e, size=size, top=top))

cap_html = []
for gi, g in enumerate(gdefs):
    spans = " ".join(f'<span class="w" data-s="{f(w["s"])}">{disp(w["text"])}</span>' for w in g["words"])
    cap_html.append(
        f'    <div id="cg{gi}" class="cg{" cg-top" if g["top"] else ""}" data-s="{f(g["s"])}" data-e="{f(g["e"])}">'
        f'<div class="cg-in" style="font-size: {g["size"]}px">{spans}</div></div>'
    )

captions = f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; }}
    .cg {{
      position: absolute;
      left: {TEXT_BOX_LEFT}px;
      width: {TEXT_BOX_WIDTH}px;
      top: {LOWER_BOTTOM - 200}px;
      height: 200px;
      display: flex;
      align-items: center;
      justify-content: center;
      overflow: visible;
      visibility: hidden;
      opacity: 0;
    }}
    .cg-top {{ top: 290px; }}
    .cg-in {{
      font-family: "TheBoldFont", sans-serif;
      line-height: 1.04;
      color: #ffffff;
      text-align: center;
      white-space: nowrap;
      -webkit-text-stroke: {STROKE}px #000000;
      paint-order: stroke fill;
      filter: drop-shadow(0 12px 22px rgba(0, 0, 0, 0.45));
    }}
    .w {{ display: inline-block; white-space: pre; margin: 0 0.07em; }}
  </style>
  <div id="root" data-composition-id="captions" data-width="1080" data-height="1920">
{chr(10).join(cap_html)}
  </div>
  <script>
    // Each group shows from data-s to data-e; each word turns brand-colored and
    // pops at its own data-s, then goes back to white when the next word starts.
    const BRAND = "{BRAND}";
    const F = 1 / {FPS};
    const tl = gsap.timeline({{ paused: true }});
    document.querySelectorAll("#root .cg").forEach((g) => {{
      const gs = +g.dataset.s, ge = +g.dataset.e;
      const inner = g.querySelector(".cg-in");
      const words = Array.from(g.querySelectorAll(".w"));
      const out = Math.max(gs + 4 * F, ge - 3 * F);
      tl.set(g, {{ visibility: "visible", opacity: 1 }}, gs);
      tl.fromTo(inner, {{ scale: 0.7, y: 50 }}, {{ scale: 1, y: 0, duration: Math.min(6 * F, out - gs), ease: "back.out(2.6)" }}, gs);
      words.forEach((w, i) => {{
        const ws = +w.dataset.s;
        const off = i + 1 < words.length ? +words[i + 1].dataset.s : ge;
        const avail = Math.round((off - ws) / F);
        tl.set(w, {{ color: BRAND }}, ws);
        if (avail >= 4) {{
          const up = Math.min(3, Math.floor(avail / 2));
          const down = Math.min(3, avail - up - 1);
          tl.fromTo(w, {{ scale: 1 }}, {{ scale: 1.14, duration: up * F, ease: "power2.out", immediateRender: false }}, ws);
          tl.to(w, {{ scale: 1.06, duration: down * F, ease: "power2.inOut" }}, ws + up * F);
        }}
        if (i + 1 < words.length) tl.set(w, {{ color: "#ffffff", scale: 1 }}, off);
      }});
      tl.to(g, {{ opacity: 0, duration: ge - out, ease: "power2.in" }}, out);
      tl.set(g, {{ opacity: 0, visibility: "hidden" }}, ge);
    }});
    window.__timelines["captions"] = tl;
  </script>
</template>
"""

# ---- hook card ----------------------------------------------------------------------
h = SEGS[0]
if h["captions_from"] is not None:
    hook_end = h["words"][h["captions_from"]]["s"]
else:
    hook_end = min(V[1], h["words"][-1]["e"] + fr(0.15))
hook_size = min(fit(line, TEXT_BOX_WIDTH - 100, 100, 56) for line in hook["lines"])
hook_spans = "\n".join(f'        <span class="hook-line">{line}</span>' for line in hook["lines"])
hook_html = f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; }}
    #hook-card {{
      position: absolute;
      left: {TEXT_BOX_LEFT + 20}px;
      width: {TEXT_BOX_WIDTH - 40}px;
      {f"top: {hook['card_top']}px;" if hook.get("card_top") else f"bottom: {1920 - LOWER_BOTTOM}px;"}
      padding: 26px 30px 20px;
      background: {BRAND};
      color: {ON_BRAND};
      font-family: "TheBoldFont", sans-serif;
      font-size: {hook_size}px;
      line-height: 1.02;
      text-align: center;
      border-radius: 20px;
      box-shadow: 0 18px 50px rgba(0, 0, 0, 0.45);
    }}
    .hook-line {{ display: block; white-space: nowrap; }}
  </style>
  <div id="root" data-composition-id="hook" data-width="1080" data-height="1920">
    <div id="hook-wrap" class="clip" data-start="0" data-duration="{f(hook_end)}">
      <div id="hook-card">
{hook_spans}
      </div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.set("#hook-card", {{ scale: 1.14, rotation: -3, opacity: 1, y: 0 }}, 0);
    tl.to("#hook-card", {{ scale: 1, rotation: -2, duration: 0.3, ease: "back.out(2.2)" }}, 0);
    tl.to("#hook-card", {{ opacity: 0, y: 30, duration: {f(4)}, ease: "power2.in" }}, {f(hook_end - 5)});
    window.__timelines["hook"] = tl;
  </script>
</template>
"""

# ---- stat chips ---------------------------------------------------------------------
stat_hosts, stat_files = [], {}
for sid, clip, wi, text, align in STATS:
    k = seg_of(clip)
    s0 = SEGS[k]["words"][wi]["s"] - 2
    d = SEGS[k]["v1"] - s0
    size = fit(text, TEXT_BOX_WIDTH - 100, 72, 48)
    stat_hosts.append((sid, s0, d))
    stat_files[sid] = f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; }}
    #{sid}-row {{ position: absolute; left: {TEXT_BOX_LEFT}px; width: {TEXT_BOX_WIDTH}px; top: 300px; display: flex; justify-content: {align}; }}
    #{sid}-chip {{
      background: {BRAND};
      color: {ON_BRAND};
      font-family: "TheBoldFont", sans-serif;
      font-size: {size}px;
      line-height: 1;
      padding: 20px 30px 16px;
      border-radius: 16px;
      white-space: nowrap;
      box-shadow: 0 14px 40px rgba(0, 0, 0, 0.45);
      opacity: 0;
    }}
  </style>
  <div id="root" data-composition-id="{sid}" data-width="1080" data-height="1920">
    <div id="{sid}-wrap" class="clip" data-start="0" data-duration="{f(d)}">
      <div id="{sid}-row"><div id="{sid}-chip">{text}</div></div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.fromTo("#{sid}-chip", {{ scale: 0.5, opacity: 0, rotation: -4, y: 0 }}, {{ scale: 1, opacity: 1, rotation: -2, duration: 0.28, ease: "back.out(2.4)" }}, 0);
    tl.to("#{sid}-chip", {{ opacity: 0, y: -24, duration: {f(4)}, ease: "power2.in" }}, {f(d - 5)});
    window.__timelines["{sid}"] = tl;
  </script>
</template>
"""

# ---- CTA ----------------------------------------------------------------------------
cta_dur = TOTAL - cta_start
pulse1 = freeze_start - cta_start + 3
cta_html = f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; }}
    #cta-row {{
      position: absolute; left: {TEXT_BOX_LEFT}px; width: {TEXT_BOX_WIDTH}px; top: {LOWER_BOTTOM - 200}px; height: 200px;
      display: flex; align-items: center; justify-content: center; gap: 26px;
      font-family: "TheBoldFont", sans-serif;
    }}
    #cta-dm {{
      font-size: 110px; line-height: 1; color: #ffffff;
      -webkit-text-stroke: {STROKE}px #000000; paint-order: stroke fill;
      filter: drop-shadow(0 12px 22px rgba(0, 0, 0, 0.45));
    }}
    #cta-chip {{
      font-size: 112px; line-height: 1; color: {ON_BRAND}; background: {BRAND};
      padding: 22px 34px 16px; border-radius: 18px;
      box-shadow: 0 16px 44px rgba(0, 0, 0, 0.5);
    }}
  </style>
  <div id="root" data-composition-id="cta" data-width="1080" data-height="1920">
    <div id="cta-wrap" class="clip" data-start="0" data-duration="{f(cta_dur)}">
      <div id="cta-row"><div id="cta-dm">DM ME</div><div id="cta-chip">{CTA_WORD}</div></div>
    </div>
  </div>
  <script>
    const tl = gsap.timeline({{ paused: true }});
    tl.set("#cta-dm", {{ scale: 0.6, y: 40 }}, 0);
    tl.to("#cta-dm", {{ scale: 1, y: 0, duration: 0.22, ease: "back.out(2.6)" }}, 0);
    tl.set("#cta-chip", {{ scale: 0.4, rotation: -8 }}, 0);
    tl.to("#cta-chip", {{ scale: 1, rotation: -3, duration: 0.3, ease: "back.out(2.4)" }}, 0.24);
    tl.to("#cta-chip", {{ scale: 1.1, duration: {f(5)}, ease: "power2.out" }}, {f(pulse1)});
    tl.to("#cta-chip", {{ scale: 1, duration: {f(5)}, ease: "power2.in" }}, {f(pulse1 + 5)});
    tl.to("#cta-chip", {{ scale: 1.1, duration: {f(5)}, ease: "power2.out" }}, {f(pulse1 + 13)});
    tl.to("#cta-chip", {{ scale: 1, duration: {f(5)}, ease: "power2.in" }}, {f(pulse1 + 18)});
    window.__timelines["cta"] = tl;
  </script>
</template>
"""

# ---- index.html ---------------------------------------------------------------------
media, sound, cam_js = [], [], []
for k, s in enumerate(SEGS):
    v0, v1 = s["v0"], s["v1"]
    media.append(
        f'        <video id="v{k + 1}" class="clip" src="assets/clips/{s["clip"]}.mp4" muted playsinline '
        f'data-start="{f(v0)}" data-duration="{secs((v1 - v0) / FPS - 0.0005)}" '
        f'data-media-start="{secs(v0 / FPS - s["O"])}" data-track-index="0" '
        f'style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover"></video>'
    )
    a_start = s["a_in"] + s["O"]
    fade_in = 0.02 if k == 0 else max(0.03, min(0.1, s["fw"] - s["a_in"]))
    fade_out = max(0.03, min(0.1, s["a_out"] - s["lw"]))
    sound.append(
        f'      <audio id="a{k + 1}" src="assets/clips/{s["clip"]}.m4a" '
        f'data-start="{secs(a_start)}" data-duration="{secs(s["a_out"] - s["a_in"])}" '
        f'data-media-start="{secs(s["a_in"])}" data-fade-in="{fade_in:.2f}" data-fade-out="{fade_out:.2f}" '
        f'data-track-index="{3 + k % 2}"></audio>'
    )
    z0, z1 = s["zoom"]
    punch = s.get("punch")
    pf = s["words"][punch[0]]["s"] if punch else None
    if punch and v0 < pf < v1 - 6:
        pz = punch[1]
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {z0} }}, {{ scale: {z1}, duration: {f(pf - v0)}, ease: "none", immediateRender: false }}, {f(v0)});')
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {z1} }}, {{ scale: {pz}, duration: {f(4)}, ease: "power3.out", immediateRender: false }}, {f(pf)});')
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {pz} }}, {{ scale: {round(pz + 0.02, 3)}, duration: {f(v1 - pf - 4)}, ease: "none", immediateRender: false }}, {f(pf + 4)});')
    else:
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {z0} }}, {{ scale: {z1}, duration: {f(v1 - v0)}, ease: "none", immediateRender: false }}, {f(v0)});')
lz = SEGS[-1]["zoom"][1]
media.append(
    f'        <img id="freeze" class="clip" src="assets/clips/{freeze_img.name}" '
    f'data-start="{f(freeze_start)}" data-duration="{f(TOTAL - freeze_start)}" data-track-index="0" '
    f'style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover" />'
)
cam_js.append(f'      tl.fromTo("#cam", {{ scale: {lz} }}, {{ scale: {round(lz + 0.04, 3)}, duration: {f(TOTAL - freeze_start)}, ease: "power1.out", immediateRender: false }}, {f(freeze_start)});')


def host(hid, start, dur, track, kind, z):
    return (
        f'      <div id="{hid}" data-composition-id="{hid}" data-composition-src="compositions/{hid}.html" '
        f'data-start="{f(start)}" data-duration="{f(dur)}" data-track-index="{track}" data-track-kind="{kind}" '
        f'data-width="1080" data-height="1920" style="z-index: {z}"></div>'
    )


hosts = [host("hook", 0, hook_end, 1, "graphics", 3)]
hosts += [host(sid, s0, d, 1, "graphics", 3) for sid, s0, d in stat_hosts]
hosts.append(host("cta", cta_start, cta_dur, 1, "graphics", 3))
hosts.append(host("captions", 0, cta_start, 2, "captions", 4))

index = f"""<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
    <style>
      * {{ margin: 0; padding: 0; box-sizing: border-box; }}
      html, body {{ width: 1080px; height: 1920px; overflow: hidden; background: #000; }}
      #cam {{ position: absolute; inset: 0; transform-origin: 50% 36%; }}
    </style>
  </head>
  <body>
    <!-- variant: {variant} -->
    <div id="root" data-composition-id="main" data-start="0" data-duration="{f(TOTAL)}" data-width="1080" data-height="1920">
      <div id="cam">
{chr(10).join(media)}
      </div>
{chr(10).join(sound)}
{chr(10).join(hosts)}
    </div>
    <script>
      const tl = gsap.timeline({{ paused: true }});
{chr(10).join(cam_js)}
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
"""

(ROOT / "compositions").mkdir(exist_ok=True)
(ROOT / "index.html").write_text(index)
(ROOT / "compositions/captions.html").write_text(captions)
(ROOT / "compositions/hook.html").write_text(hook_html)
(ROOT / "compositions/cta.html").write_text(cta_html)
for sid, body in stat_files.items():
    (ROOT / f"compositions/{sid}.html").write_text(body)

print(f"variant {variant}: {f(TOTAL)}s, {len(SEGS)} shots, {len(gdefs)} caption groups, hook text {hook_size}px")
for k, s in enumerate(SEGS):
    print(f"  {s['clip']} picture {f(s['v0']):>9}-{f(s['v1']):<9} audio {secs(s['a_in'] + s['O']):>9}-{secs(s['a_out'] + s['O']):<9}"
          f" {' '.join(w['text'] for w in s['sel'])[:60]}")
for line in seam_report:
    print("  seam", line)
