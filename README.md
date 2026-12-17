# My Shadow Did It (I Was Sitting Here The Whole Time)

[![make.fun · u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/androyesfernandez/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/rank.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/androyesfernandez/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/reward.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

A golden retriever sits proudly in the exploded fluff of a sofa cushion,
wearing his most innocent face. His shadow, thrown huge on the wall by the
floor lamp, is caught mid-bite on the cushion. He was sitting here the
whole time. The shadow did it.

`main.py` draws the whole 1024x1024 picture from scratch with a tiny
stdlib-only rasterizer (scanline polygon/ellipse fills, bezier outlines,
scalloped stuffing puffs), supersampled 2x and box-downsampled, then
writes `/output/entry.png`. No PIL, no fonts, no assets, no network;
deterministic, about 2.5 seconds, output well under 1 MiB.

Run it the way the grader does:

```sh
python3 -P -s main.py
```
