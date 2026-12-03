# Ad: "Kitchen designers, DM KITCHEN"

52 s, 1080x1920. Render: `out/ad-kitchen.mp4` (gitignored). Footage and
LUTs live in Drive and stay out of git.

## Cut

| Shot | Clip | Line | Seam in |
| --- | --- | --- | --- |
| Hook | IMG_0225 (iPhone, as shot) | Kitchen designers, your best leads aren't searching for you yet. | |
| 1 | C3526 | They're scrolling at night, saving photos of kitchens they wish they had. | cut on the selfie whip-down; the Sony still sees the phone up, it drops as he talks |
| 2 | C3528 | If your work isn't in front of them... one of three quotes. | L |
| 3 | C3529 take 2 | I'm Philip, and I've helped over fifty local businesses... | J (he stands up off the bench) |
| 4 | C3530 | We help turn your finished kitchens... months before they're ready for you. | L |
| 5 | C3531 take 3 | When they're ready, you're the designer they already trust... | J |
| 6 | C3533 last take | We build it with you... never have to pay an agency ever again. | L |
| 7 | C3534 take 2 | If you're ready to put real money into growth, message me the word kitchen... | J |

C3525 is the same hook take filmed on the Sony at the same moment (every word
2.00 s later than on the iPhone), if you ever want a wide angle of the selfie.

## Grade

Sony A7C II, S-Log3 / S-Gamut3.Cine, shot vertical. `prep_clips.py` pulls
exposure 1.5 stops in log space, then applies **910 Ground S-Log3 Cine**
(David Eby). The plain SLog3 → Rec.709 conversion LUT read hot and turned
skin red in this sun; 910 Ground kept skin natural with a softer highlight
rolloff. Change `LOOK_LUT` / `EXPOSURE_STOPS` and re-run the prep to try
another look. The iPhone hook is untouched (its file is SDR Rec.709).

## Rebuild

```bash
python3 prep_clips.py <folder with C35xx.MP4 + IMG_0225.MOV> <folder with the .cube LUTs>
python3 build_edit.py
L="node ../../.claude/skills/hyperframes/scripts/plugin-cli.mjs"
$L check --safe-zone reels
$L render --output out/ad-kitchen.mp4
```

`build_edit.py` trims each word's end to where the voice actually stops (the
transcriber stretches the last word before a pause), so pauses stay tight.
