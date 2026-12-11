"""Conservative single-frame meld semantics; no native/image or game-state access.

Source convention is opt-in: player-left/middle/right sideways positions mean
upstream/opposite/downstream. The user confirmed this convention for pon on 2026-12-11.
The recognition caller enables it for pon only; kan source remains unknown.
"""

from statistics import median

_SEATS = ("self", "right", "opposite", "left")
_ORIENTATION = dict(self=0, right=270, opposite=180, left=90)


def _code(tile):
    value = tile.get("value")
    if tile.get("status", "valid") != "valid" or not isinstance(value, str):
        return None
    if len(value) != 2 or value[1] not in "mpsz" or value[0] not in "0123456789":
        return None
    if value[1] == "z" and value[0] not in "1234567":
        return None
    return "5" + value[1] if value[0] == "0" else value


def _position(tile, seat):
    x, y, w, h = tile["local_box"]
    axis = 0 if seat in ("self", "opposite") else 1
    center = (x + w / 2, y + h / 2)[axis]
    sign = -1 if seat in ("right", "opposite") else 1
    return sign * center, (w, h)[axis], (y + h / 2, x + w / 2)[axis]


def _stack_pair(tiles, seat):
    """Require explicit stack linkage plus overlapping projected tile positions.

    A rectangle overlap alone could be duplicate detections or perspective.
    stacked_on references another visible_index; current detector does not emit it.
    """
    by_id = {t["visible_index"]: t for t in tiles}
    pairs = []
    for t in tiles:
        other = by_id.get(t.get("stacked_on"))
        if other is None or other is t:
            continue
        a, aw, _ = _position(t, seat)
        b, bw, _ = _position(other, seat)
        if abs(a - b) < min(aw, bw) * 0.5 and t.get("horizontal") and other.get("horizontal"):
            pairs.append((other["visible_index"], t["visible_index"]))
    return pairs


def _shape(tiles, seat):
    # Coincident detections are not additional tiles. Only an explicitly linked
    # stack may occupy the same projected position.
    stack_ids = {frozenset(pair) for pair in _stack_pair(tiles, seat)}
    for a, b in zip(tiles, tiles[1:], strict=False):
        pa, wa, _ = _position(a, seat)
        pb, wb, _ = _position(b, seat)
        if abs(pb - pa) < min(wa, wb) * 0.45:
            if frozenset((a["visible_index"], b["visible_index"])) not in stack_ids:
                return False
    horizontal = sum(t.get("horizontal") is True for t in tiles)
    backs = sum(t.get("face_down") is True for t in tiles)
    if len(tiles) == 3:
        return horizontal == 1 and not backs
    if len(tiles) != 4:
        return False
    codes = [_code(t) for t in tiles if not t.get("face_down")]
    same = bool(codes) and None not in codes and len(set(codes)) == 1
    return same and (
        (backs == 2 and horizontal == 0)
        or (backs == 0 and horizontal == 1)
        or (backs == 0 and horizontal == 2 and len(_stack_pair(tiles, seat)) == 1)
    )


def _partitions(tiles, seat):
    if not tiles:
        return [[]]
    found = []
    for size in (3, 4):
        head = tiles[:size]
        if len(head) != size or not _shape(head, seat):
            continue
        for rest in _partitions(tiles[size:], seat):
            found.append([head, *rest])
            if len(found) > 1:
                return found
    return found


def _group(tiles, seat, verified, boundary):
    sideways = [t["visible_index"] for t in tiles if t.get("horizontal") is True]
    codes = [_code(t) for t in tiles]
    backs = [i for i, t in enumerate(tiles) if t.get("face_down") is True]
    kind = subtype = source = "unknown"
    evidence = {
        "boundary": boundary,
        "display_order": "player_left_to_right",
        "source_convention_verified": verified,
        "face_down_indices": [tiles[i]["visible_index"] for i in backs],
        "orientation_conflicts": [],
    }
    for t in tiles:
        angle = t.get("orientation")
        if angle is not None:
            delta = (angle - _ORIENTATION[seat]) % 180
            if delta != (90 if t.get("horizontal") else 0):
                evidence["orientation_conflicts"].append(t["visible_index"])
    reason = "incomplete, unreadable or ambiguous visible meld; no missing tile inferred"
    if boundary != "ambiguous_partition" and not evidence["orientation_conflicts"]:
        if len(tiles) == 3 and len(sideways) == 1 and None not in codes and not backs:
            if len(set(codes)) == 1:
                kind, subtype = "pon", "open"
            elif len({c[1] for c in codes}) == 1 and codes[0][1] != "z":
                nums = sorted(int(c[0]) for c in codes)
                if nums == list(range(nums[0], nums[0] + 3)):
                    kind, subtype = "chi", "open"
        elif len(tiles) == 4 and _shape(tiles, seat):
            kind = "kan"
            if backs == [0, 3] and not sideways:
                subtype, source = "concealed", "not_applicable"
            elif backs:
                kind = "unknown"
            elif _stack_pair(tiles, seat):
                subtype = "added"
            else:
                subtype = "open"
        if kind != "unknown":
            reason = "visible adjacent tiles, sideways/back evidence and tile-code relation"
            if kind == "chi":
                source = _SEATS[(_SEATS.index(seat) - 1) % 4]
                evidence["source_basis"] = "chi upstream rule; no discard history reconstructed"
            if kind == "pon" and verified:
                logical = [t for t in tiles if "stacked_on" not in t]
                side = [i for i, t in enumerate(logical) if t.get("horizontal")]
                if len(side) == 1:
                    pos = side[0]
                    # End positions can be read for a four-tile open kan too;
                    # middle positions of kan need a separately verified convention.
                    offset = -1 if pos == 0 else 1 if pos == len(logical) - 1 else 2
                    if len(logical) == 3 or pos in (0, len(logical) - 1):
                        source = _SEATS[(_SEATS.index(seat) + offset) % 4]
            if source == "unknown":
                reason += "; source display convention not verified or position ambiguous"
    if evidence["orientation_conflicts"]:
        reason = "horizontal flag conflicts with seat-relative classified orientation"
    return dict(
        status="valid" if kind != "unknown" and source != "unknown" else "unknown",
        type=kind,
        subtype=subtype,
        from_seat=source,
        tile_indices=[t["visible_index"] for t in tiles],
        tiles=[t.get("value") for t in tiles],
        sideways_indices=sideways,
        reason=reason,
        evidence=evidence,
    )


def infer_meld_groups(tiles, seat, *, source_convention_verified=False):
    """Return ordered groups without inventing cards or cross-gap combinations.

    Required: visible_index, local_box=[x,y,w,h], value, horizontal (relative
    to the owning seat). Optional status defaults to valid for legacy callers.
    face_down and stacked_on are explicit detector evidence, never guessed here.
    A type can be known while group status remains unknown because source is not.
    """
    if seat not in _SEATS:
        raise ValueError(f"unknown seat: {seat}")
    if not tiles:
        return []
    ids = [t["visible_index"] for t in tiles]
    if len(set(ids)) != len(ids):
        raise ValueError("visible_index must be unique within a seat")
    for tile in tiles:
        box = tile.get("local_box", ())
        if len(box) != 4 or box[2] <= 0 or box[3] <= 0:
            raise ValueError("meld tile requires a positive local_box")
    ordered = sorted(tiles, key=lambda t: _position(t, seat)[0])
    chunks = [[ordered[0]]]
    for prev, tile in zip(ordered, ordered[1:], strict=False):
        a, aw, cross_a = _position(prev, seat)
        b, bw, cross_b = _position(tile, seat)
        scale = median((aw, bw))
        if b - a - (aw + bw) / 2 > scale * 0.35 or abs(cross_a - cross_b) > scale:
            chunks.append([])
        chunks[-1].append(tile)
    result = []
    for chunk in chunks:
        partitions = _partitions(chunk, seat)
        if len(partitions) == 1:
            for group in partitions[0]:
                result.append(
                    _group(
                        group, seat, source_convention_verified, "unique_adjacent_shape_partition"
                    )
                )
        else:
            result.append(_group(chunk, seat, source_convention_verified, "ambiguous_partition"))
    return result
