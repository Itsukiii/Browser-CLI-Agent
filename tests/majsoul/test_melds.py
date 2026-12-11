"""Pure semantic tests: no native engine, screenshots, or browser access."""

import pytest
from majsoul.melds import infer_meld_groups


def tiles(codes, sideways=(0,), seat="self", start=0):
    result = []
    for i, code in enumerate(codes):
        p = start + i * 40
        x, y = {"self": (p, 0), "right": (0, -p), "opposite": (-p, 0), "left": (0, p)}[seat]
        result.append(
            dict(value=code, visible_index=i, horizontal=i in sideways, local_box=[x, y, 40, 40])
        )
    return result


@pytest.mark.parametrize(
    "seat,upstream",
    [("self", "left"), ("right", "self"), ("opposite", "right"), ("left", "opposite")],
)
def test_chi_source_is_rule_not_discard_history(seat, upstream):
    group = infer_meld_groups(tiles(["4s", "0s", "6s"], seat=seat), seat)[0]
    assert group["type"] == "chi" and group["from_seat"] == upstream
    assert group["tiles"] == ["4s", "0s", "6s"]


@pytest.mark.parametrize("seat", ["self", "right", "opposite", "left"])
@pytest.mark.parametrize("side,offset", [(0, -1), (1, 2), (2, 1)])
def test_opt_in_pon_position_mapping(seat, side, offset):
    ts = tiles(["0p", "5p", "5p"], (side,), seat)
    assert infer_meld_groups(ts, seat)[0]["from_seat"] == "unknown"
    group = infer_meld_groups(ts, seat, source_convention_verified=True)[0]
    seats = ["self", "right", "opposite", "left"]
    assert group["type"] == "pon"
    assert group["from_seat"] == seats[(seats.index(seat) + offset) % 4]


def test_honors_not_chi_unknown_codes_not_filled():
    assert infer_meld_groups(tiles(["1z", "2z", "3z"]), "self")[0]["type"] == "unknown"
    ts = tiles(["3z", "3z", "3z"])
    ts[1]["status"] = "unknown"
    assert infer_meld_groups(ts, "self")[0]["type"] == "unknown"
    assert infer_meld_groups(ts[:2], "self")[0]["type"] == "unknown"


def test_no_fourth_tile_invented_and_explicit_four_kan():
    assert infer_meld_groups(tiles(["3z"] * 3), "self")[0]["type"] == "pon"
    group = infer_meld_groups(tiles(["3z"] * 4), "self")[0]
    assert group["type"] == "kan" and group["subtype"] == "open"
    assert len(group["tile_indices"]) == 4


def test_explicit_backs_required_for_concealed_kan():
    ts = tiles([None, "5m", "0m", None], ())
    assert infer_meld_groups(ts, "self")[0]["type"] == "unknown"
    ts[0]["face_down"] = ts[3]["face_down"] = True
    group = infer_meld_groups(ts, "self")[0]
    assert (group["type"], group["subtype"], group["from_seat"]) == (
        "kan",
        "concealed",
        "not_applicable",
    )


def test_added_kan_needs_explicit_stack_and_overlap():
    ts = tiles(["5p", "0p", "5p", "5p"], (0, 1))
    assert infer_meld_groups(ts, "self")[0]["type"] == "unknown"
    ts[1]["stacked_on"] = 0
    ts[1]["local_box"] = [0, 20, 40, 40]
    ts[2]["local_box"] = [40, 0, 40, 40]
    ts[3]["local_box"] = [80, 0, 40, 40]
    group = infer_meld_groups(ts, "self")[0]
    assert group["type"] == "kan" and group["subtype"] == "added"


def test_gap_preserves_complete_group_beside_fragment():
    ts = tiles(["3z"] * 3)
    ts.append(dict(value="3z", visible_index=9, horizontal=False, local_box=[240, 0, 40, 40]))
    groups = infer_meld_groups(ts, "self")
    assert [g["type"] for g in groups] == ["pon", "unknown"]
    assert groups[1]["tile_indices"] == [9]


def test_not_just_every_three_tiles():
    ts = tiles(["3z"] * 6, (0, 1))
    groups = infer_meld_groups(ts, "self")
    assert len(groups) == 1 and groups[0]["type"] == "unknown"
    ts = tiles(["3z"] * 6, (0, 3))
    assert [g["type"] for g in infer_meld_groups(ts, "self")] == ["pon", "pon"]


def test_multiple_valid_partitions_remain_ambiguous():
    ts = tiles(["3z"] * 7, (0, 4))
    group = infer_meld_groups(ts, "self")[0]
    assert group["type"] == "unknown"
    assert group["evidence"]["boundary"] == "ambiguous_partition"


def test_orientation_conflict_and_absent_sideways_reject():
    ts = tiles(["3z"] * 3)
    ts[0]["orientation"] = 0
    group = infer_meld_groups(ts, "self")[0]
    assert group["type"] == "unknown"
    assert group["evidence"]["orientation_conflicts"] == [0]
    assert infer_meld_groups(tiles(["3z"] * 3, ()), "self")[0]["type"] == "unknown"


def test_unknown_geometry_and_duplicate_ids_rejected():
    ts = tiles(["3z"] * 3)
    ts[1]["visible_index"] = 0
    with pytest.raises(ValueError, match="unique"):
        infer_meld_groups(ts, "self")
    with pytest.raises(ValueError, match="seat"):
        infer_meld_groups([], "north")


def test_real_recorded_05_08_objects_without_native():
    import json
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "docs/evidence/LITE-05/05.1-pc/after"
    for sample in ("05", "08"):
        state = json.loads((root / sample / "state.json").read_text(encoding="utf-8"))
        group = infer_meld_groups(state["players"]["right"]["melds"]["value"], "right")[0]
        assert group["type"] == "pon" and group["from_seat"] == "unknown"
        assert group["tile_indices"] == [0, 1, 2]
        if sample == "08":
            groups = infer_meld_groups(state["players"]["opposite"]["melds"]["value"], "opposite")
            assert len(groups) == 3
            assert all(g["type"] == "unknown" for g in groups)
            assert sorted(i for g in groups for i in g["tile_indices"]) == list(range(9))


def test_overlapping_duplicate_shapes_not_three_tiles():
    ts = tiles(["3z"] * 3)
    ts[1]["local_box"] = ts[0]["local_box"].copy()
    assert infer_meld_groups(ts, "self")[0]["type"] == "unknown"


def test_user_confirmed_pc_pon_source_in_recognizer():
    import json
    from pathlib import Path

    from majsoul.recognition import Recognizer

    root = Path(__file__).resolve().parents[2] / "docs/evidence/LITE-05/05.1-pc/after"
    rec = object.__new__(Recognizer)
    for sample in ("05", "08"):
        state = json.loads((root / sample / "state.json").read_text(encoding="utf8"))
        group = rec.meld_groups(state["players"]["right"]["melds"]["value"], "right")[0]
        assert group["from_seat"] == "self"
        assert group["status"] == "valid"
