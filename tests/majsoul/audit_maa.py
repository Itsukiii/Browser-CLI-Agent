"""Synthetic known templates; controller supplies RAM only. No network or inputs."""

import json
import threading
from dataclasses import asdict

import cv2
import numpy as np
from audit_replay import PROCESS, SPEC, clock, save
from maa.custom_recognition import CustomRecognition
from maa.define import LoggingLevelEnum
from maa.pipeline import JAnd, JColorMatch, JCustomRecognition, JTemplateMatch
from maa.tasker import Tasker
from majsoul.recognition import Recognizer

from bca.lite._native_vision import NativeVision


class Replay:
    connected = True
    bound_page_id = "memory"
    calls = 0

    def screencap(self):
        self.calls += 1
        return self.image.copy()


class Probe(CustomRecognition):
    def analyze(self, context, argv):
        self.thread = threading.get_ident()
        score = float(cv2.matchTemplate(argv.image, self.template, cv2.TM_CCOEFF_NORMED).max())
        return self.AnalyzeResult((0, 0, 1, 1), dict(peak=score))


def main():
    cv2.setNumThreads(1)
    Tasker.set_stdout_level(LoggingLevelEnum.Off)
    bridge = Replay()
    bridge.image = np.zeros((80, 56, 3), np.uint8)
    native = NativeVision(bridge, SPEC, True)
    result = dict(owner=threading.get_ident(), rss0=PROCESS.memory_info().rss)
    start = clock()
    try:
        native.start()
        result["startup_ms"] = (clock() - start) * 1000
        res, t = native.resource, native.tasker
        templates = Recognizer(SPEC.bundle, None).templates["hand"]
        images = {
            k + ".png": cv2.cvtColor(v, cv2.COLOR_RGB2BGR)
            for k, v in templates.items()
            if k != "5z"
        }
        a, b = "1s.png", "8p.png"
        img = bridge.image = cv2.copyMakeBorder(
            images[a], 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=(245, 245, 245)
        )
        start = clock()
        for k, v in images.items():
            assert res.override_image(k, v)
        result.update(preload_ms=(clock() - start) * 1000, rss1=PROCESS.memory_info().rss)
        probe = Probe()
        probe.template = images[a]
        assert res.register_custom_recognition("AuditProbe", probe)

        def post(algo, param, pixels=img):
            return t.post_recognition(algo, param, pixels).wait()

        def tm(names, index=0, pixels=img):
            return post(
                "TemplateMatch",
                JTemplateMatch(template=names, threshold=[0.0], order_by="Score", index=index),
                pixels,
            )

        def detail(job):
            task = job.get()
            return dict(
                ok=job.succeeded,
                nodes=[
                    (
                        n.name if hasattr(n, "name") else "node",
                        n.recognition.raw_detail if n.recognition else None,
                    )
                    for n in task.nodes
                ]
                if task
                else [],
            )

        def override():
            assert res.override_image("audit.png", images[a])
            return tm(["audit.png"])

        def pipeline():
            return t.post_task("AuditStart", nodes).wait()

        def node(k):
            return dict(
                recognition="TemplateMatch",
                template=k,
                threshold=0.0,
                pre_delay=0,
                post_delay=0,
                timeout=100,
            )

        nodes = dict(
            AuditStart=dict(next=["AuditA"], pre_delay=0, post_delay=0),
            AuditA=dict(node(a), next=["AuditB"]),
            AuditB=node(b),
        )
        for label, call in dict(
            resident=lambda: tm([a]),
            second=lambda: tm([b]),
            override=override,
            ab=lambda: tm([a, b]),
            ba=lambda: tm([b, a]),
            duplicate=lambda: tm([a, a]),
            index1=lambda: tm([a, b], 1),
            two_objects=lambda: tm([a, b], pixels=np.hstack((img, img))),
            all36=lambda: tm(list(images)),
            custom=lambda: post("Custom", JCustomRecognition(custom_recognition="AuditProbe")),
            color=lambda: post("ColorMatch", JColorMatch(lower=[[240] * 3], upper=[[255] * 3])),
            conjunction=lambda: post(
                "And", JAnd(all_of=[dict(node(a), sub_name="one"), dict(node(b), sub_name="two")])
            ),
            and_miss_first=lambda: post(
                "And", JAnd(all_of=[dict(node(b), sub_name="two"), dict(node(a), sub_name="one")])
            ),
            and_hit=lambda: post(
                "And",
                JAnd(all_of=[dict(node(a), sub_name="first"), dict(node(a), sub_name="second")]),
            ),
            two_roi=lambda: post(
                "And",
                JAnd(
                    all_of=[
                        dict(node(a), roi=[0, 0, 56, 80], sub_name="left"),
                        dict(node(a), roi=[56, 0, 56, 80], sub_name="right"),
                    ]
                ),
                np.hstack((img, img)),
            ),
            pipeline_success=lambda: t.post_task("AuditStart", dict(nodes, AuditB=node(a))).wait(),
            pipeline=pipeline,
            miss=lambda: post("TemplateMatch", JTemplateMatch(template=[b], threshold=[0.999])),
        ).items():
            rows = []
            for _ in range(6 if label == "pipeline" else 11):
                count = bridge.calls
                start = clock()
                job = call()
                done = clock()
                data = detail(job)
                rows.append(
                    [
                        (done - start) * 1000,
                        (clock() - done) * 1000,
                        bridge.calls - count,
                        len(data["nodes"]),
                        data["ok"],
                    ]
                )
            result[label] = dict(samples=rows, example=data)
            print(label, rows[-1], str(data)[:185], flush=True)
        result["callback_thread"] = probe.thread
        for label, func in [
            ("cv_single", lambda: cv2.matchTemplate(img, images[a], cv2.TM_CCOEFF_NORMED).max()),
            ("double_capture", lambda: (native.capture(), native.capture())),
            ("single_capture", native.capture),
        ]:
            samples = []
            for _ in range(11):
                start = clock()
                func()
                samples.append((clock() - start) * 1000)
            result[label] = samples
        # Same real pose, full single-template oracle versus merged results.
        from audit_replay import PRIVATE
        from majsoul.geometry import locate, rectify, symbol
        from PIL import Image

        page = locate(np.array(Image.open(PRIVATE / "rounds-01/0129.png").convert("RGB")))
        from majsoul.geometry import region_box, tile_faces

        hand = region_box(
            json.loads((SPEC.bundle / "layout-pc.json").read_text())["regions"]["hand"]
        )
        real = []
        for face in tile_faces(page.image, hand)[:4]:
            query, _ = symbol(rectify(page.image, face["quad"], 0, True))
            pixels = cv2.copyMakeBorder(
                cv2.cvtColor(query, cv2.COLOR_RGB2BGR),
                4,
                4,
                4,
                4,
                cv2.BORDER_CONSTANT,
                value=(245, 245, 245),
            )
            sample = []
            for _ in range(6):
                start = clock()
                single = [
                    detail(tm([name], pixels=pixels))["nodes"][0][1]["all"] for name in images
                ]
                middle = clock()
                merged = detail(tm(list(images), pixels=pixels))["nodes"][0][1]["all"]
                sample.append(
                    dict(
                        single_ms=(middle - start) * 1000,
                        merged_ms=(clock() - middle) * 1000,
                        empty=sum(not g for g in single),
                        n=len(merged),
                        keys=sorted(merged[0]) if merged else [],
                        scores_equal=sorted(z["score"] for g in single for z in g)
                        == sorted(z["score"] for z in merged),
                    )
                )
            real.append(sample)
        result["real"] = real
        result["rss2"] = PROCESS.memory_info().rss
    finally:
        start = clock()
        result["close"] = asdict(native.close())
        result["close_ms"] = (clock() - start) * 1000
        result["rss3"] = PROCESS.memory_info().rss
        save("api.json", result)
        print(result["close"])


if __name__ == "__main__":
    main()
