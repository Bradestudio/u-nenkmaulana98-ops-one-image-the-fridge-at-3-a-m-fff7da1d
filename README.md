# One Image: The Fridge at 3 A.M. — the cake did it

[![make.fun · u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/Bradestudio/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/Bradestudio/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)

Entry for make.fun bounty **[“One Image: The Fridge at 3 A.M.”](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d)**
(slug `u-nenkmaulana98-ops-one-image-the-fridge-at-3-a-m-fff7da1d`, $2, top 3 paid, deadline 13 Dec 2026 13:40 WIB).

## The image

The fridge door has just opened at exactly 3:00 (clock, top left) and the
cake slice has been caught **eating itself**: a bite is already missing
from its point, a chunk of itself is on the fork halfway to its mouth,
and frosting is smeared all round its guilty O. The milk carton on guard
duty (star badge, stern brows) is pointing straight at it; the pickle in
its jar has its hands to its cheeks. Up on the top shelf the jam and the
cheese slept through the whole thing.

One frame, one joke, no text: the leftovers' secret night life, busted.

## How to run

Python 3.13, standard library only. A tiny scanline rasteriser drawn in
the program renders the scene at 2x, box-downsamples to 1024x1024, and
writes the PNG by hand with `zlib` + `struct`. No network, no files read,
no external assets, deterministic (two runs write identical bytes).

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
# writes out/entry.png (1024x1024, well under the 1 MiB gate)
```

Without `MAKEFUN_OUTPUT_DIR` it writes `/output/entry.png`, as the
harness expects.

## Files

- `main.py` — the whole entry: canvas, scene, PNG writer
- `LICENSE` — MIT
- `README.md` — this file
