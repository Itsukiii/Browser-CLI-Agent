"""GEMM normalized correlation alternative; leave Maa arbitration in place."""

import cv2
import numpy as np
from audit_replay import (
    PANEL,
    SPEC,
    Cached,
    LiveWorker,
    compare,
    frame,
    inventory,
    original,
    rec,
    run,
    save,
    signature,
)


class Bank(Cached):
    def __init__(self, w):
        super().__init__(w)
        self.groups = {}
        for group in w.recognizer.templates.values():
            a = [v for k, v in group.items() if k != "5z"]
            x = np.stack(a).astype(np.float32).reshape(len(a), -1, 3)
            x -= x.mean(axis=1, keepdims=True)
            x = x.reshape(len(a), -1)
            self.groups[tuple(map(id, a))] = (x / np.linalg.norm(x, axis=1, keepdims=True)).T.copy()

    def __call__(self, image, templates):
        bank = self.groups.get(tuple(map(id, templates.values())))
        if bank is None or image.shape != (80, 56, 3):
            return super().__call__(image, templates)
        # 81 translations, channel-centered normalized correlation. No accepted
        # label is produced here; decision thresholds and native checks stay intact.
        view = np.lib.stride_tricks.sliding_window_view(image, (72, 48), axis=(0, 1))
        x = np.ascontiguousarray(view.transpose(0, 1, 3, 4, 2), dtype=np.float32).reshape(81, -1, 3)
        x -= image_means(image)[:, None, :]
        x = x.reshape(81, -1)
        norm = np.sqrt(np.einsum("ij,ij->i", x, x))
        if np.min(norm) < 1:
            return super().__call__(image, templates)
        scores = ((x @ bank) / norm[:, None]).max(axis=0)
        if not np.isfinite(scores).all():
            raise ValueError("invalid score")
        return sorted(zip(templates, scores.tolist(), strict=True), key=lambda z: (-z[1], z[0]))


def image_means(image):
    return cv2.boxFilter(image, cv2.CV_32F, (48, 72), anchor=(0, 0))[:9, :9].reshape(81, 3)


def main():
    cv2.setNumThreads(1)
    paths = inventory()
    w = LiveWorker(SPEC)
    rows = []
    try:
        bank = Bank(w)
        for i in range(6):
            for name in paths if not i else PANEL:
                f = frame(paths[name])
                pair = {}
                for mode in ["base", "bank"] if i % 2 == 0 else ["bank", "base"]:
                    rec.screen = original if mode == "base" else bank
                    if hasattr(w, "fast"):
                        w.fast.cache.clear()
                    if not i:
                        w.recognizer.layout = None
                    state, row = run(w, f, f"{name}-{mode}-{i}")
                    pair[mode] = signature(state), row
                a, b = pair["base"], pair["bank"]
                rows.append(
                    dict(sample=name, iteration=i, base=a[1], bank=b[1], delta=compare(a[0], b[0]))
                )
                if len(rows) % 10 == 0:
                    print(len(rows), round(a[1]["ms"]), round(b[1]["ms"]), flush=True)
                    save("bank.json", dict(rows=rows))
    finally:
        rec.screen = original
        save("bank.json", dict(rows=rows, close=w.close()))


if __name__ == "__main__":
    main()
