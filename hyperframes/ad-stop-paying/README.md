# Ad: "Stop paying an agency"

About 30 s, 1080x1920, built from the "New ads" Drive folder, in four hook
variants that share one body. Renders land in `out/ad-<variant>.mp4`
(gitignored).

```bash
python3 build_edit.py stop    # or fire | burned | business
L="node ../../.claude/skills/hyperframes/scripts/plugin-cli.mjs"
$L check --safe-zone reels
$L render --output out/ad-stop.mp4
```

All variants write the same `index.html`, so build, check and render one at a
time. The committed HTML is the `stop` variant.

## Hooks

| Variant | Clip | Line | Into the body |
| --- | --- | --- | --- |
| stop | IMG_5820 | Stop paying a marketing agency for ads that don't work. Do this instead. | L-cut |
| fire | IMG_5814 | Do not fire your marketing agency until you hear this. | J-cut |
| burned | IMG_5828 | If you've already been burned by a marketing agency, this one's for you. | L-cut |
| business | IMG_5831 | You didn't build a real business to wait on an ad agency to call you back. | L-cut |

Other usable hooks in the folder: 5818 (stop, faster), 5811/5812 (don't renew
your ad contract), 5824 (don't spend another month...), 5825/5826, 5827, 5808,
5810, 5854.

## Body

| Clip | Line | Seam in |
| --- | --- | --- |
| IMG_5837 | You've got the reviews, the team, and you're already spending on ads. | from hook |
| IMG_5840 | One month is packed (stops before "and") | L |
| IMG_5845 | (far down the hallway, crash zoom) And the next is quiet. | hard cut on "packed", 0.24 s beat |
| IMG_5834 | I'll get you known in your area... 90 days or less, or we'll work for free until you do. | J |
| IMG_5848 | We've run this same system for more than 50 local businesses... | L |
| IMG_5851 | Your ads go live within seven days of getting your videos. | L |
| IMG_5850 | DM me local and I'll show you how this works for your business. | straight (no tail for a J) |

## J and L cuts

Each clip is a muted `<video>` plus an `<audio>` of the same file. The audio
is laid end to end with a 0.14 s breath between lines, and room tone
crossfades at every join. Picture cuts are then moved off those joins: an L
brings the next shot in under the end of the current line (it uses the
pre-roll before the next line starts), a J starts the next line under the
current shot (it uses the tail after the current line ends). `build_edit.py`
clamps each move to the footage that exists and prints what it got.

For the next shoot: keep rolling a full second after each line. Most clips
here stop about 0.1 s after the last word, which rules out J-cuts on most
seams.

## Rebuild from scratch

Footage isn't in git. Put each Drive original in `assets/clips/` as
`<number>.mp4` after leveling and re-encoding:

```bash
ffmpeg -i IMG_5820.MP4 -vf "scale=1080:1920:flags=lanczos,fps=30" -c:v libx264 -crf 18 -g 15 \
  -pix_fmt yuv420p -af "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000" -c:a aac -b:a 192k \
  -movflags +faststart assets/clips/5820.mp4
```

`build_edit.py` makes the `.m4a` audio and the end freeze frame itself. Word
timings are already in `assets/words/`. For a new clip:
`NODE_USE_ENV_PROXY=1 $L transcribe assets/clips/<n>.mp4 --engine parakeet`
(the env var lets the speech model download through a proxy), then move
`assets/clips/transcript.json` to `assets/words/<n>.json`.

## Trial reel captions (@philiprunsads)

One caption per hook, for posting the four renders as Instagram Trial Reels
through Metricool (brand "philiprunsads"). Cover frame: 500 ms in, with the
hook card showing.

**stop** (ad-stop.mp4)

> Paying an agency every month and still not sure where your next job is coming from? Stop.
>
> We run local Instagram ads that get you known in your area. Ads go live within 7 days of getting your videos, and if you don't make your investment back in 90 days, we work for free until you do.
>
> DM me LOCAL and I'll show you how it works for your business.

**fire** (ad-fire.mp4)

> Before you cancel your agency, watch this.
>
> Most local businesses I talk to already have the reviews, the team and the ad budget. What's missing is a system built for their area. We've run ours for 50+ local businesses, from contractors to salons.
>
> DM me LOCAL and I'll show you how it would work for yours.

**burned** (ad-burned.mp4)

> Got burned by a marketing agency? You're not the only one.
>
> Here's how we do it differently: your ads go live within 7 days, and if you follow the system and don't make your investment back in 90 days, we work for free until you do.
>
> DM me LOCAL and I'll walk you through it.

**business** (ad-business.mp4)

> You built a real business. You shouldn't be waiting on an agency to call you back.
>
> One month packed, the next one quiet? Local Instagram ads fix the slow months. 50+ local businesses run this system, from contractors to salons.
>
> DM me LOCAL and I'll show you how it works for yours.
