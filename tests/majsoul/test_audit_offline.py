"""The experimental screen must expose all rivals, including ties and flat inputs."""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest


@pytest.fixture
def audit(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parent))
    return pytest.importorskip("audit_bank")


@pytest.mark.parametrize("flat", [True, False])
def test_matrix_peaks(audit, flat):
    rng = np.random.default_rng(75)
    bank = {str(i): rng.integers(0, 256, (72, 48, 3), dtype=np.uint8) for i in range(4)}
    bank["4"] = bank["0"].copy()
    w = SimpleNamespace(recognizer=SimpleNamespace(templates={"hand": bank}))
    screen = audit.Bank(w)
    image = np.full((80, 56, 3), 245, np.uint8)
    if not flat:
        image[1:73, 7:55] = bank["0"]
    for group in [bank, dict(reversed(bank.items()))]:
        a = dict(audit.original(image, group))
        b = dict(screen(image, group))
        assert a.keys() == b.keys()
        for key in a:
            assert a[key] == pytest.approx(b[key], abs=2e-5)
        assert b["4"] == pytest.approx(b["0"], abs=2e-5)


def test_comparison_never_hides_missing_or_rotated_objects(audit):
    a = [("valid", [(1, 2, 3, 4, 0, False, 0.99, False)])]
    assert not audit.compare(a, a)
    assert audit.compare(a, [("valid", [])])
    assert audit.compare(a, [("valid", [(1, 2, 3, 4, 90, False, 0.99, False)])])
