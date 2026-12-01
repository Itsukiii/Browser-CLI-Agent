"""One-factor real DPR2 60s method crossover, serial whole-business observations."""

import asyncio
import sys
from pathlib import Path

from bca.lite.quiz_assets import quiz_vision_bundle
from tests.lite.quiz_perf_lab import run

if __name__ == "__main__":
    methods = [int(m) for m in sys.argv[2:]]
    assert sorted(methods) == [3, 5]
    with quiz_vision_bundle() as bundle:
        asyncio.run(run(Path(sys.argv[1]), bundle, ["lean"] * 2, confirm_methods=methods))
