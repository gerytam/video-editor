#!/usr/bin/env python3
"""Trim, grade and level the source clips for the kitchen designers ad.

    python3 prep_clips.py <folder with the camera originals> <folder with the LUTs>

Sony A7C II clips are S-Log3 / S-Gamut3.Cine, shot vertical (the files carry a
rotation flag, so they decode as 2160x3840). Each one is trimmed to its take
plus a margin for J/L cuts, pulled down EXPOSURE_STOPS in log space, run
through LOOK_LUT, scaled to 1080x1920 at 30 fps, and its audio (camera
channel 2; channel 1 is empty) leveled to -16 LUFS.

The iPhone hook is left exactly as shot: resized only, no color change.

Word timings for the full clips live in assets/words/full/<clip>.json (from
`hyperframes transcribe --engine parakeet`). This writes assets/words/<clip>.json
shifted to match each trimmed clip, which build_edit.py reads.
"""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else None
LUTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None

LOOK_LUT = "910_ground_slog3_cine.cube"   # 910 Ground by David Eby, S-Log3 / S-Gamut3.Cine input
EXPOSURE_STOPS = -1.5                     # applied in S-Log3 code space before the LUT
SLOG3_CODE_PER_STOP = 261.5 * 0.30103 / 1023  # S-Log3 curve: 261.5 code values per decade
MARGIN = 2.5                              # seconds kept around each take for J/L cuts

# clip, (first word, end word) index range in assets/words/full/<clip>.json
TAKES = {
    "C3526": (0, 12),    # They're scrolling at night... (take 1, straight after lowering the phone)
    "C3528": (6, 24),    # If your work isn't in front of them... one of three quotes.
    "C3529": (14, 27),   # I'm Philip and I've helped over fifty... (take 2, stands up)
    "C3530": (0, 29),    # We help turn your finished kitchens... ready for you.
    "C3531": (10, 27),   # When they are ready, you're the designer... price. (take 3)
    "C3533": (72, 102),  # We build it with you... pay an agency ever again. (last take)
    "C3534": (26, 47),   # If you're ready to put real money into growth... game plan. (take 2)
}


def words_full(clip):
    data = json.loads((ROOT / "assets/words/full" / f"{clip}.json").read_text())
    return data if isinstance(data, list) else data["words"]


def duration(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return float(out)


def prep_sony(clip):
    src = SRC / f"{clip}.MP4"
    w = words_full(clip)
    a, b = TAKES[clip]
    start = max(0.0, w[a]["start"] - MARGIN)
    end = min(duration(src), w[b - 1]["end"] + MARGIN)
    off = int(round(-EXPOSURE_STOPS * SLOG3_CODE_PER_STOP * 65535))
    expo = f"clip(val-{off},0,65535)"
    vf = (f"scale=1080:1920:in_range=full:flags=lanczos,format=rgb48le,"
          f"lutrgb=r='{expo}':g='{expo}':b='{expo}',"
          f"lut3d=file='{LUTS / LOOK_LUT}':interp=tetrahedral,"
          f"fps=30,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p")
    af = "pan=mono|c0=c1,highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000"
    out = ROOT / "assets/clips" / f"{clip}.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(src),
                    "-vf", vf, "-af", af, "-c:v", "libx264", "-preset", "medium", "-crf", "16", "-g", "15",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)], check=True)
    shifted = [dict(x, start=round(x["start"] - start, 3), end=round(x["end"] - start, 3))
               for x in w if x["end"] > start and x["start"] < end]
    first = next(i for i, x in enumerate(shifted) if x["start"] >= w[a]["start"] - start - 0.001)
    (ROOT / "assets/words" / f"{clip}.json").write_text(json.dumps(shifted, indent=0))
    return f"{clip}: {start:.2f}-{end:.2f}s, take = words {first}-{first + (b - a)}"


def prep_hook():
    out = ROOT / "assets/clips/hook.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(SRC / "IMG_0225.MOV"),
                    "-vf", "scale=1080:1920:flags=lanczos,fps=30", "-c:v", "libx264", "-preset", "medium",
                    "-crf", "16", "-g", "15", "-pix_fmt", "yuv420p",
                    "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000", "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(out)], check=True)
    return "hook: resized only"


if __name__ == "__main__":
    if not SRC or not LUTS:
        sys.exit(__doc__)
    (ROOT / "assets/clips").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [pool.submit(prep_hook)] + [pool.submit(prep_sony, c) for c in TAKES]
        for j in jobs:
            print(j.result())
