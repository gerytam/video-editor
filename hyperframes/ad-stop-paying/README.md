# Ad: "Stop paying an agency"

31 s, 1080x1920, built from the "New ads" Drive folder. Render:
`out/ad-stop-paying.mp4` (gitignored).

| Cut | Clip | Line |
| --- | --- | --- |
| Hook | IMG_5820 | Stop paying a marketing agency for ads that don't work. Do this instead. |
| 1 | IMG_5836 | You've got the reviews, the team, and you're already spending on ads. |
| 2 | IMG_5840 | One month is packed and the next is quiet. |
| 3 | IMG_5834 | I'll get you known in your area... 90 days or less, or we'll work for free until you do. |
| 4 | IMG_5848 | We've run this same system for more than 50 local businesses... |
| 5 | IMG_5851 | Your ads go live within seven days of getting your videos. |
| CTA | IMG_5850 | DM me local and I'll show you how this works for your business. |

Other usable hook takes in the folder: 5818 (same line, faster, static
framing), 5814/5817 ("Do not fire your marketing agency until you hear this"),
5811/5812 ("Do not renew your ad contract..."), 5825/5826, 5828, 5854.

## Rebuild from scratch

Footage isn't in git. Put the Drive originals in `assets/clips/` as
`<number>.mp4` after leveling and re-encoding each one:

```bash
ffmpeg -i IMG_5820.MP4 -vf "scale=1080:1920:flags=lanczos,fps=30" -c:v libx264 -crf 18 -g 15 \
  -pix_fmt yuv420p -af "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000" -c:a aac -b:a 192k \
  -movflags +faststart assets/clips/5820.mp4
ffmpeg -sseof -0.05 -i assets/clips/5850.mp4 -frames:v 1 -q:v 2 assets/clips/5850-last.jpg
```

Word timings are already in `assets/words/`. Then:

```bash
L="node ../../.claude/skills/hyperframes/scripts/plugin-cli.mjs"
python3 build_edit.py                 # writes index.html + compositions/
$L check --safe-zone reels
$L render --output out/ad-stop-paying.mp4
```

New clip: `NODE_USE_ENV_PROXY=1 $L transcribe assets/clips/<n>.mp4 --engine parakeet`
(the env var lets the speech model download through a proxy), then move
`assets/clips/transcript.json` to `assets/words/<n>.json`.
