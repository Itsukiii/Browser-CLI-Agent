"""Start the viewer in a disposable working directory for native logs."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

home = Path(__file__).resolve().parent
root = home.parents[1]
args = [str(Path(a).resolve()) if not a.startswith("-") else a for a in sys.argv[1:]]
with tempfile.TemporaryDirectory(prefix="majsoul-viewer-") as tmp:
    env = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        TEMP=tmp,
        TMP=tmp,
        TMPDIR=tmp,
        PYTHONPATH=os.pathsep.join(str(root / p) for p in ("src", "plugins")),
    )
    with subprocess.Popen(
        [sys.executable, str(home / "server.py"), *args], cwd=tmp, env=env
    ) as child:
        try:
            code = child.wait()
        except KeyboardInterrupt:
            code = child.wait(timeout=15)
raise SystemExit(code)
