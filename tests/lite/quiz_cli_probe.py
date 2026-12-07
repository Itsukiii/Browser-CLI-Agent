"""Installed Quiz CLI through Windows ConPTY; DOM only after operations."""

import asyncio
import base64
import json
import os
import re
import sys
import time
from pathlib import Path

from bca.core.browser import BrowserSession
from examples.browser_end_to_end import evaluate
from tests.lite.test_real_cli import ROOT, Console

PATTERN = r"题号 #(\d{6}) 题目 (\d) A=(\d) B=(\d) C=(\d) D=(\d)"


async def run(output):
    output.mkdir(parents=True, exist_ok=False)
    os.environ["PYTHONUTF8"] = "1"
    report = {"events": [], "start": time.time()}
    session = BrowserSession(os.environ["BCA_CDP_ENDPOINT"])
    await session.connect()
    original = {t.target_id for t in await session.list_targets()}
    args = [
        str(ROOT / ".venv/Scripts/bca-lite.exe"),
        "--config",
        str(ROOT / "configs/lite.example.toml"),
        "--plugin",
        "quiz",
        "--create-quiz",
        "--log-level",
        "INFO",
    ]
    console = Console(args, output / "terminal.txt")
    report["command"] = args

    async def question(after=0):
        async with asyncio.timeout(30):
            while True:
                matches = list(re.finditer(PATTERN, console.plain()[after:].replace("\n", "")))
                if matches:
                    return matches[-1].groups()
                if not console.process.isalive():
                    raise AssertionError(console.plain()[-1500:])
                await asyncio.sleep(0.05)

    try:
        await console.expect("Bound Target")
        target = re.search(r"Bound Target ([^;]+);", console.plain()).group(1)
        report["target"] = target
        await session.bind(target)
        first = await question()
        offset = len(console.plain())
        second = await question(offset)
        assert first[0] != second[0], "real ten-second auto round"
        report["automatic_rounds"] = [first, second]
        for command_kind in ("correct", "wrong"):
            offset = len(console.plain())
            q = list(re.finditer(PATTERN, console.plain().replace("\n", "")))[-1].groups()
            digits = list(map(int, q[2:]))
            answer = int(q[1])
            index = (
                digits.index(answer)
                if command_kind == "correct"
                else next(i for i, v in enumerate(digits) if v != answer)
            )
            letter = "ABCD"[index]
            command = letter.lower() if command_kind == "correct" else letter
            started = time.monotonic()
            console.send(command + "\r")
            await console.expect(
                "回答正确" if command_kind == "correct" else "回答错误", after=offset
            )
            # Wait for full settlement output and native logs rather than partial terminal chunks.
            await console.expect("seconds=", after=offset)
            await asyncio.sleep(0.4)
            oracle = await evaluate(
                session,
                "({round:document.querySelector('#round').textContent,score:document.querySelector('#score').textContent})",
            )
            report["events"].append(
                dict(
                    command=command,
                    kind=command_kind,
                    visible=q,
                    oracle=oracle,
                    elapsed=time.monotonic() - started,
                )
            )
            png = await session.send("Page.captureScreenshot", {"format": "png"})
            (output / f"{command_kind}.png").write_bytes(base64.b64decode(png["data"]))
            if command_kind == "correct":
                await question(offset)
        offset = len(console.plain())
        console.send("?\r")
        await console.expect("(fresh screenshot)", after=offset)
        report["score_query"] = console.plain()[offset:]
        console.send("quit\r")
        await console.expect("CDP closed: pending=0 reader=False")
        async with asyncio.timeout(15):
            while console.process.isalive():
                await asyncio.sleep(0.1)
        report["exit_status"] = console.process.exitstatus
        report["remaining_owned"] = [
            t.target_id for t in await session.list_targets() if t.target_id == target
        ]
        report["original_preserved"] = original.issubset(
            {t.target_id for t in await session.list_targets()}
        )
        assert report["events"][0]["oracle"]["score"] == "1"
        assert report["events"][1]["oracle"]["score"] == "0"
        assert report["exit_status"] == 0 and not report["remaining_owned"]
    except BaseException as exc:
        report["failure"] = repr(exc)
        raise
    finally:
        if console.process.isalive():
            console.send("quit\r")
            try:
                await console.expect("CDP closed", after=0)
            except (TimeoutError, AssertionError):
                console.process.terminate(force=True)
        console.thread.join(timeout=3)
        await session.close()
        report["end"] = time.time()
        (output / "plain.txt").write_text(console.plain(), encoding="utf-8")
        (output / "report.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8"
        )


if __name__ == "__main__":
    asyncio.run(run(Path(sys.argv[1])))
