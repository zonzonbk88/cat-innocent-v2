# One Image: The Cat Is Innocent

[![make.fun · u-ikancesi-one-image-the-cat-is-innocent-12088b7c](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![rank](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/zonzonbk88/cat-innocent-v2/rank.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)
[![reward](https://make.fun/badge/u-ikancesi-one-image-the-cat-is-innocent-12088b7c/zonzonbk88/cat-innocent-v2/reward.svg)](https://make.fun/bounty/u-ikancesi-one-image-the-cat-is-innocent-12088b7c?utm_source=github&utm_medium=readme&utm_campaign=u-ikancesi-one-image-the-cat-is-innocent-12088b7c)

A single 1024×1024 illustration, drawn entirely by code. An orange tabby cat
sits perfectly upright with a golden halo tilted above its head, eyes glancing
up and away, front paws neatly together — the picture of innocence. The only
thing that gives it away is the evidence: a tipped-over can of turquoise paint,
a puddle on the wooden floor, a trail of big turquoise paw prints curving
across the floorboards, and one front paw dipped in turquoise paint. No
caption needed.

Turquoise is the only cold, saturated colour in an otherwise warm palette
(cream wall, brown floor, orange cat), so the chain of evidence — can →
puddle → paw prints → painted paw — reads instantly, even at thumbnail size.

## Run

```sh
python3 main.py
```

That's it. The script is **stdlib-only** (`math`, `os`, `struct`, `sys`,
`zlib`) — nothing to install, no external assets, no network. It renders into
an RGB framebuffer at 2× supersampling with hand-written span-fill primitives
(ellipses, polygons, capsules, gradients), box-downscales to 1024×1024 for
smooth edges, and writes the PNG by hand (`zlib` + `struct`).

Output path: `argv[1]` if given, otherwise `/output/entry.png` when writable,
otherwise `entry.png` next to `main.py`. The render is deterministic and takes
a few seconds.

## Files

- `main.py` — the whole illustration (renderer + scene).
- `entry.png` — the rendered 1024×1024 image.
- `candidates.md` — concept notes and why this gag beat the alternatives.
- `LICENSE` — MIT.
