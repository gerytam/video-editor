#!/usr/bin/env python3
"""Assemble the "stop paying" ad from the cut list below.

Writes index.html (the cuts + punch-ins) and compositions/*.html (hook card,
captions, stat chips, CTA). Word timings come from assets/words/<clip>.json,
made with: hyperframes transcribe assets/clips/<clip>.mp4 --engine parakeet
Text is sized here from TheBoldFont's real metrics (Pillow), so nothing
depends on font loading at render time.

Re-running overwrites those files, so after hand edits in Studio, edit the
HTML instead of re-running this.

To try another hook: change the first CUTS entry and HOOK_LINES, re-run,
then `hyperframes check --safe-zone reels` and render.
"""
import json
import math
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parent
FONT_FILE = ROOT / "assets/fonts/theboldfont.ttf"
FPS = 30
BRAND = "#FFE800"
ON_BRAND = "#000000"

# clip id, media in (s), media out (s), start zoom, end zoom, punch (word index, zoom) or None
CUTS = [
    ("5820", 0.20, 4.48, 1.00, 1.04, None),       # hook: "Stop paying a marketing agency..."
    ("5836", 0.06, 3.98, 1.12, 1.15, None),       # "You've got the reviews, the team..."
    ("5840", 0.28, 3.32, 1.00, 1.04, None),       # "One month is packed and the next is quiet."
    ("5834", 0.50, 8.58, 1.06, 1.08, (19, 1.20)), # punch in on "ninety"
    ("5848", 0.12, 4.95, 1.00, 1.03, (8, 1.12)),  # punch in on "fifty"
    ("5851", 0.92, 4.14, 1.10, 1.13, None),       # "Your ads go live within seven days..."
    ("5850", 0.00, 2.92, 1.00, 1.05, None),       # CTA: "DM me local..."
]
FREEZE = 1.0  # seconds holding the last frame under the CTA card

HOOK_LINES = ["STOP PAYING", "AN AGENCY FOR ADS", "THAT DON'T WORK"]
HOOK_CAPTIONS_FROM_WORD = 10  # captions take over at "Do this instead."

# id, cut index, word index that triggers it, text (held to the end of that cut)
STATS = [
    ("stat90", 3, 19, "90 DAYS OR WE WORK FREE", "center"),
    ("stat50", 4, 8, "50+ LOCAL BUSINESSES", "center"),
    ("stat7", 5, 5, "LIVE IN 7 DAYS", "flex-end"),  # his head is frame-left in 5851
]
CTA_WORD = "LOCAL"

DISPLAY = {"ninety": "90", "fifty": "50", "seven": "7"}
MAX_WORDS = 3
PAUSE_BREAK = 0.2
# Never end a caption group on one of these (or on a number): carry it forward.
WEAK = {"the", "a", "an", "and", "or", "to", "in", "of", "for", "with", "is", "your", "my",
        "on", "at", "from", "than", "more", "this", "i'll", "we'll", "you'll", "you've",
        "you're", "we've"}

# Layout, in px on the 1080x1920 canvas. Instagram Reels keeps x 65-1015, y 269-1248 clear.
TEXT_BOX_LEFT, TEXT_BOX_WIDTH = 80, 920
LOWER_BOTTOM = 1236  # bottom edge of the lower text zone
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


def f(t):
    """Frame index -> seconds string, rounded DOWN so a clip never starts after its first frame is sampled."""
    return f"{math.floor(t / FPS * 1e6) / 1e6:.6f}".rstrip("0").rstrip(".")


def fr(sec):
    return int(round(sec * FPS))


def load_words(clip):
    data = json.loads((ROOT / "assets/words" / f"{clip}.json").read_text())
    return data if isinstance(data, list) else data["words"]


# ---- timeline, all in integer frames ------------------------------------------------
cuts = []
pos = 0
for clip, mi, mo, z0, z1, punch in CUTS:
    mi_f, mo_f = fr(mi), fr(mo)
    dur_f = mo_f - mi_f
    words = []
    for w in load_words(clip):
        if w["end"] <= mi + 0.02 or w["start"] >= mo - 0.02:
            continue
        words.append({
            "text": w["text"],
            "s": pos + max(fr(w["start"]), mi_f) - mi_f,
            "e": pos + min(fr(w["end"]), mo_f) - mi_f,
        })
    cuts.append(dict(clip=clip, mi=mi_f, dur=dur_f, start=pos, z0=z0, z1=z1, punch=punch, words=words))
    pos += dur_f
freeze_start = pos
TOTAL = pos + fr(FREEZE)


def word_frame(ci, wi):
    return cuts[ci]["words"][wi]["s"]


def disp(text):
    core = text.strip(".,?!")
    return DISPLAY.get(core.lower(), core).upper()


FONT_FACE = '@font-face { font-family: "TheBoldFont"; src: url("assets/fonts/theboldfont.ttf"); }'

# ---- captions -----------------------------------------------------------------------
cap_words = []
for ci, c in enumerate(cuts[:-1]):  # the CTA card carries the last clip
    ws = c["words"][HOOK_CAPTIONS_FROM_WORD:] if ci == 0 else c["words"]
    for w in ws:
        cap_words.append(dict(w, cut=ci))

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

cap_end_limit = cuts[-1]["start"]
gdefs = []
for gi, g in enumerate(groups):
    s = g[0]["s"]
    e = g[-1]["e"] + fr(0.35)
    if gi + 1 < len(groups):
        e = min(e, groups[gi + 1][0]["s"])
    cut = cuts[g[-1]["cut"]]
    e = min(e, cut["start"] + cut["dur"])  # a caption never hangs over the next shot
    e = max(min(e, cap_end_limit), g[-1]["e"])
    text = " ".join(disp(w["text"]) for w in g)
    # +0.14em per word for the .w side margins
    size = CAPTION_MAX
    while size > CAPTION_MIN and (text_width(text, size) + 0.14 * size * len(g)) * CAPTION_POP > TEXT_BOX_WIDTH - 40 - STROKE:
        size -= 2
    gdefs.append(dict(words=g, s=s, e=e, size=size))

cap_html = []
for gi, g in enumerate(gdefs):
    gid = f"cg{gi}"
    spans = " ".join(
        f'<span class="w" data-s="{f(w["s"])}">{disp(w["text"])}</span>' for w in g["words"]
    )
    cap_html.append(
        f'    <div id="{gid}" class="cg" data-s="{f(g["s"])}" data-e="{f(g["e"])}">'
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
hook_end = word_frame(0, HOOK_CAPTIONS_FROM_WORD)
hook_size = min(fit(line, TEXT_BOX_WIDTH - 100, 100, 56) for line in HOOK_LINES)
hook_spans = "\n".join(f'        <span class="hook-line">{line}</span>' for line in HOOK_LINES)
hook = f"""<template>
  <style>
    {FONT_FACE}
    #root {{ position: absolute; inset: 0; }}
    #hook-card {{
      position: absolute;
      left: {TEXT_BOX_LEFT + 20}px;
      width: {TEXT_BOX_WIDTH - 40}px;
      bottom: {1920 - LOWER_BOTTOM}px;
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
for sid, ci, wi, text, align in STATS:
    s = word_frame(ci, wi) - 2
    e = cuts[ci]["start"] + cuts[ci]["dur"]
    d = e - s
    size = fit(text, TEXT_BOX_WIDTH - 100, 72, 48)
    stat_hosts.append((sid, s, d))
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
cta_start = cuts[-1]["words"][0]["s"]
cta_dur = TOTAL - cta_start
pulse1 = freeze_start - cta_start + 3
cta = f"""<template>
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
media, cam_js = [], []
for i, c in enumerate(cuts):
    # A hair short of the cut so back-to-back clips never overlap in float math.
    dur = f"{math.floor(c['dur'] / FPS * 1e6) / 1e6 - 0.0005:.6f}"
    media.append(
        f'        <video id="v{i + 1}" class="clip" src="assets/clips/{c["clip"]}.mp4" playsinline '
        f'data-has-audio="true" data-start="{f(c["start"])}" data-duration="{dur}" '
        f'data-media-start="{f(c["mi"])}" data-fade-in="0.02" data-fade-out="0.03" data-track-index="0" '
        f'style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover"></video>'
    )
    s, e = c["start"], c["start"] + c["dur"]
    if c["punch"]:
        wi, pz = c["punch"]
        p = c["words"][wi]["s"]
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {c["z0"]} }}, {{ scale: {c["z1"]}, duration: {f(p - s)}, ease: "none", immediateRender: false }}, {f(s)});')
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {c["z1"]} }}, {{ scale: {pz}, duration: {f(4)}, ease: "power3.out", immediateRender: false }}, {f(p)});')
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {pz} }}, {{ scale: {round(pz + 0.02, 3)}, duration: {f(e - p - 4)}, ease: "none", immediateRender: false }}, {f(p + 4)});')
    else:
        cam_js.append(f'      tl.fromTo("#cam", {{ scale: {c["z0"]} }}, {{ scale: {c["z1"]}, duration: {f(c["dur"])}, ease: "none", immediateRender: false }}, {f(s)});')
last = cuts[-1]
media.append(
    f'        <img id="freeze" class="clip" src="assets/clips/{last["clip"]}-last.jpg" '
    f'data-start="{f(freeze_start)}" data-duration="{f(TOTAL - freeze_start)}" data-track-index="0" '
    f'style="position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover" />'
)
cam_js.append(f'      tl.fromTo("#cam", {{ scale: {last["z1"]} }}, {{ scale: {round(last["z1"] + 0.04, 3)}, duration: {f(TOTAL - freeze_start)}, ease: "power1.out", immediateRender: false }}, {f(freeze_start)});')


def host(hid, start, dur, track, kind, z):
    return (
        f'      <div id="{hid}" data-composition-id="{hid}" data-composition-src="compositions/{hid}.html" '
        f'data-start="{f(start)}" data-duration="{f(dur)}" data-track-index="{track}" data-track-kind="{kind}" '
        f'data-width="1080" data-height="1920" style="z-index: {z}"></div>'
    )


hosts = [host("hook", 0, hook_end, 1, "graphics", 3)]
hosts += [host(sid, s, d, 1, "graphics", 3) for sid, s, d in stat_hosts]
hosts.append(host("cta", cta_start, cta_dur, 1, "graphics", 3))
hosts.append(host("captions", 0, cap_end_limit, 2, "captions", 4))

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
    <div id="root" data-composition-id="main" data-start="0" data-duration="{f(TOTAL)}" data-width="1080" data-height="1920">
      <div id="cam">
{chr(10).join(media)}
      </div>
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
(ROOT / "compositions/hook.html").write_text(hook)
(ROOT / "compositions/cta.html").write_text(cta)
for sid, body in stat_files.items():
    (ROOT / f"compositions/{sid}.html").write_text(body)

print(f"total {f(TOTAL)}s, {len(cuts)} cuts, {len(gdefs)} caption groups, hook text {hook_size}px")
for c in cuts:
    print(f"  {c['clip']} @ {f(c['start']):>7}  dur {f(c['dur'])}")
for sid, s, d in stat_hosts:
    print(f"  {sid} @ {f(s)} for {f(d)}")
print(f"  hook 0-{f(hook_end)}, cta @ {f(cta_start)}, freeze @ {f(freeze_start)}")
print("  groups:", " | ".join(f'{" ".join(disp(w["text"]) for w in g["words"])} ({g["size"]})' for g in gdefs))
