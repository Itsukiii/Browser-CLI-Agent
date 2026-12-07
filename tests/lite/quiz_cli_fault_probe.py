"""Real timer crossing and Target loss through installed ConPTY CLI."""

import asyncio
import json
import os
import re
import sys
from pathlib import Path

from bca.core.browser import BrowserSession
from examples.browser_end_to_end import evaluate
from tests.lite.test_real_cli import ROOT, Console


async def run(output):
    output.mkdir(parents=True, exist_ok=False)
    os.environ["PYTHONUTF8"] = "1"
    report = {}
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    console = Console(
        [
            str(ROOT / ".venv/Scripts/bca-lite.exe"),
            "--config",
            str(ROOT / "configs/lite.example.toml"),
            "--plugin",
            "quiz",
            "--create-quiz",
            "--log-level",
            "INFO",
        ],
        output / "terminal.txt",
    )

    async def oracle():
        return await evaluate(
            session,
            "({round:document.querySelector('#round').textContent,score:document.querySelector('#score').textContent})",
        )

    try:
        await console.expect("Bound Target")
        target = re.search(r"Bound Target ([^;]+);", console.plain()).group(1)
        await session.bind(target)
        async with asyncio.timeout(20):
            while True:
                left = await evaluate(
                    session, "Number(document.querySelector('#time').textContent)"
                )
                if 0 < left <= 0.2:
                    break
                await asyncio.sleep(0.02)
        report["seconds_remaining_at_send"] = left
        report["before"] = await oracle()
        offset = len(console.plain())
        console.send("A\r")
        await console.expect("Rejected:", after=offset)
        await asyncio.sleep(0.4)
        report["after_race"] = await oracle()
        report["race_output"] = console.plain()[offset:]
        assert report["after_race"]["score"] == report["before"]["score"]
        assert "target=confirm" not in report["race_output"]
        offset = len(console.plain())
        console.send("?\r")
        await console.expect("(fresh screenshot)", after=offset)
        report["query"] = console.plain()[offset:]
        await session.connection.send("Target.closeTarget", {"targetId": target})
        await console.expect("Target/transport lost or session retired")
        offset = len(console.plain())
        console.send("A\r")
        await console.expect("Rejected:", after=offset)
        report["lost_output"] = console.plain()[offset:]
        console.send("quit\r")
        await console.expect("CDP closed: pending=0 reader=False")
        async with asyncio.timeout(10):
            while console.process.isalive():
                await asyncio.sleep(0.1)
        report["exit_status"] = console.process.exitstatus
        report["original_preserved"] = original.issubset(
            {t.target_id for t in await session.list_targets()}
        )
        assert report["exit_status"] == 0
    except BaseException as exc:
        report["failure"] = repr(exc)
        raise
    finally:
        if console.process.isalive():
            console.send("quit\r")
            try:
                await console.expect("CDP closed")
            except (TimeoutError, AssertionError):
                console.process.terminate(force=True)
        console.thread.join(timeout=3)
        await session.close()
        (output / "plain.txt").write_text(console.plain(), encoding="utf-8")
        (output / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )


if __name__ == "__main__":
    asyncio.run(run(Path(sys.argv[1])))
