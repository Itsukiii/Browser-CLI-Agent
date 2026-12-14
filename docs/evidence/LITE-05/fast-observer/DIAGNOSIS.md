# P0 baseline diagnosis

Pinned baseline f944867; six retained real PC images, same recognizer before optimization.
Raw per-domain counts are baseline-domains.json. 08 hand + four rivers: 1980 native jobs,
55 detected tiles. Opposite melds alone: 1296 jobs for nine tiles. 01 hand:468 jobs/14 tiles.
These are measured jobs; wall times fluctuate under this host and are not online Hz.
Each nonblank pose tests 36 templates; rotations and 1s/8p retry explain additional jobs.

Chosen bounded optimization: screen all classes with identical OpenCV normalized correlation,
then native-verify top two color-compatible candidates. Keep all rival scores for margin,
zero-clamp negative screening scores like native no-hit. No threshold reduction.
Compare every object against the full native baseline before trusting screening equivalence.
Fast/Full use independent owner threads and native objects because Full is measured in seconds.
Debug will use browser-side quad overlay; no per-Fast-frame annotated PNG encoding.
Capture retains its two geometry checks; evidence keyed by Frame ID permits dropping only
one redundant outer pre-capture measurement; post-recognition check remains.
CDP endpoint currently unavailable; RPC sub-times and online sparse/dense Hz not yet verified.
