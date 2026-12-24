"""Revisioned JSON-pointer patches compatible with the S04 client.

#194 (S11): retain the reference's exact compact JSON comparison. Avoid
# encoding entire frames or every subtree in Python just to compare them.
# Reuse known sizes, measure small subtrees directly, and answer some
# single edits by inspection. Full or delta, operations and order stay
# byte-identical (tests/server/test_view_delta_equivalence.py).
"""

import json
import zlib
from typing import Any

from karst41.server.protocol import MAX_FRAME, Frame, ProtocolError, validate
from karst41.server.sessions import Session

_COMPACT = {"ensure_ascii": False, "separators": (",", ":")}

# The carried sizes rely on the zone view replacing its grids, never editing them in
# place (zone_view.build). The test suite and the equivalence runs set this, so a
# grid reused by identity with different content fails loudly instead of sending a
# wrong delta.
CHECK_REUSE = False


def _size(value: object) -> int:
    """The reference: the byte length of the compact encoding."""
    return len(json.dumps(value, **_COMPACT).encode("utf-8"))


class Measure:
    """Sizes in bytes of compact JSON values, valid for one publication.

    Reuse the sizes of immutable grids and other measured fields.
    The rest of the object usually fits in one small encoder pass.
    Keep the objects alive for as long as their ids are keys in the
    memo.
    """

    __slots__ = ("memo", "nonfinite", "encoder")

    def __init__(self) -> None:
        self.memo: dict[int, tuple[object, int]] = {}
        self.nonfinite = False  # A NaN or infinity, which encode() refuses (allow_nan=False).
        self.encoder = json.JSONEncoder(ensure_ascii=False, allow_nan=False, separators=(",", ":"))

    def __call__(self, value: object) -> int:
        hit = self.memo.get(id(value))
        if hit is not None and hit[0] is value:
            return hit[1]
        if isinstance(value, dict):
            size = self._object(value)
        elif isinstance(value, list) and value and type(value[0]) in (int, dict):
            # A row of tiles, or a list of actor updates or patch ops.
            # Encode the list once instead of starting one encoder per
            # entry. This is exact even for a mixed list.
            size = self._dump(value)
        elif isinstance(value, (list, tuple)):
            size = 2 + max(0, len(value) - 1)
            for item in value:
                size += self._child(item)
        else:
            size = self._dump(value)
        self.memo[id(value)] = (value, size)
        return size

    def _object(self, value: dict[Any, Any]) -> int:
        """Measure the fields we haven't already counted in one batch."""
        rest: dict[Any, Any] = {}
        known = 0
        for key, item in value.items():
            previous = self.memo.get(id(item))
            if previous is not None and previous[0] is item:
                amount = previous[1]
            elif key in ("tiles", "remembered", "looks", "legend", "charted", "service"):
                # Keep the large, often unchanged parts for the next view.
                amount = self._child(item)
            else:
                rest[key] = item
                continue
            # One colon and a comma per known field. For a non-string
            # key, let the encoder convert it and subtract {:null}.
            name = self._dump(key) if isinstance(key, str) else self._dump({key: None}) - 7
            known += name + 2 + amount
        if rest:
            return known + self._dump(rest)
        # Just braces and known fields. The last field has no comma.
        return known + (1 if value else 2)

    def replacement(self, path: str, new: object) -> int:
        """The size of [{"op":"replace","path":path,"value":new}] without building it.

        Each child already in the memo contributes its measured size.
        """
        return _REPLACE_FIXED + self._dump(path) + self(new)

    def smaller(self, ops: list[dict[str, Any]], path: str, new: dict[Any, Any] | list[Any]) -> bool:
        """Strict comparison. The reference sends the whole value on a tie."""
        if "/" not in path[1:]:
            # First level beneath the document. Reuse unchanged views.
            return self(ops) < self.replacement(path, new)
        if len(ops) == 1 and ops[0]["op"] == "replace":
            # A direct child costs one slash and its key in the path.
            # A dict adds at least braces, two quotes and a colon. An
            # array adds brackets and siblings, beating any index width
            # except [value], where the costs tie. Measure escapes and
            # deeper changes in full.
            segment = ops[0]["path"][len(path)+1:]
            if "/" not in segment and "~" not in segment:
                return isinstance(new, dict) or len(new) > 1
        # A survey keeps unchanged rows intact. Use their exact sizes
        # while comparing rows with the cost of the whole new grid.
        if path in ("/body/tiles", "/body/remembered") and isinstance(new, list):
            return self._dump(ops) < self.replacement(path, new)
        return self._dump(ops) < _REPLACE_FIXED + self._dump(path) + self._child(new)

    def _child(self, item: object) -> int:
        hit = self.memo.get(id(item))
        if hit is not None and hit[0] is item:
            return hit[1]
        size = self._dump(item)
        self.memo[id(item)] = (item, size)
        return size

    def _dump(self, value: object) -> int:
        if type(value) is str:
            # The same escaping as ensure_ascii=False for a JSON string.
            return len(json.encoder.encode_basestring(value).encode("utf-8"))
        if type(value) is int:
            return len(str(value))
        if value is None or value is True:
            return 4
        if value is False:
            return 5
        try:
            text = self.encoder.encode(value)
        except ValueError:
            self.nonfinite = True  # Measured as _size does; encode() would refuse it.
            text = json.dumps(value, **_COMPACT)
        return len(text.encode("utf-8"))


# len('[{"op":"replace","path":' + ',"value":' + '}]'), the fixed bytes of a one-op replacement.
_REPLACE_FIXED = _size([{"op": "replace", "path": "", "value": 0}]) - _size("") - _size(0)


def changes(old: Any, new: Any, path: str = "", measure: Measure | None = None) -> list[dict[str, Any]]:
    return _changes(old, new, path, measure if measure is not None else Measure())


def _changes(old: Any, new: Any, path: str, measure: Measure) -> list[dict[str, Any]]:
    if old == new:
        return []
    ops: list[dict[str, Any]] = []
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            if key in old and key in new and old[key] == new[key]:
                continue
            child = path + "/" + str(key).replace("~", "~0").replace("/", "~1")
            if key not in new:
                ops.append({"op": "remove", "path": child})
            elif key not in old:
                ops.append({"op": "add", "path": child, "value": new[key]})
            else:
                ops.extend(_changes(old[key], new[key], child, measure))
    elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        only_cells = True
        # A previous survey row has the same brackets, commas and
        # unchanged cells. Adjust its exact cost by the changed digits.
        previous = measure.memo.get(id(old))
        row_size = previous[1] if previous is not None and previous[0] is old else 0
        for index, (before, after) in enumerate(zip(old, new)):
            if before is after:
                continue
            if before == after:
                # Equal needn't mean the same JSON, e.g. True, 1 and 1.0.
                row_size = 0
                continue
            child = path + f"/{index}"
            if type(after) is int:
                if row_size:
                    if type(before) is int:
                        row_size += len(str(after)) - len(str(before))
                    else:
                        row_size = 0
                ops.append({"op": "replace", "path": child, "value": after})
            else:
                only_cells = False
                ops.extend(_changes(before, after, child, measure))
        if only_cells and row_size:
            measure.memo[id(new)] = new, row_size
        if only_cells and len(ops) > 1:
            # Compare a few cell replacements with the whole row. Their
            # values cost the same either way. Each extra op adds the
            # replacement envelope minus one byte (one comma for two
            # brackets); each path adds "/index". The array itself costs
            # n+1 bytes of brackets and commas and at least one byte per
            # untouched value. Fall through on ties or insufficient proof.
            envelope = _REPLACE_FIXED + measure._dump(path)
            suffix = 1 + len(str(len(new) - 1))
            if (len(ops) - 1) * envelope + len(ops) * suffix < 2 * len(new):
                return ops
    else:
        return [{"op": "replace", "path": path, "value": new}]
    if not path or measure.smaller(ops, path, new):
        return ops
    return [{"op": "replace", "path": path, "value": new}]


def _payload(frame: Frame, measure: Measure) -> int:
    """len() of encode(frame)'s JSON payload, with encode()'s checks."""
    validate(frame.type, frame.data)
    # A memo hit can refer to a subtree measured while comparing patches.
    # Preserve the encoder's verdict for this entire publication.
    size = measure(frame.object())
    if measure.nonfinite:
        raise ProtocolError("invalid JSON payload")
    if not 0 < size <= MAX_FRAME:
        raise ProtocolError("frame exceeds 256 KiB")
    return size


def _digest(value: object) -> int:
    return zlib.crc32(json.dumps(value, **_COMPACT).encode("utf-8"))


class ViewStore:
    def __init__(self) -> None:
        self.previous: dict[str, Any] | None = None
        # Sizes of the previous body's top-level values (the tile grid, memory,
        # legend, charted and look grids, which the zone view reuses by identity
        # until they change). They stay valid for the same reason the diff does:
        # a published document is never modified afterwards.
        self.carry: dict[int, tuple[object, int]] = {}
        self.measure: Measure | None = None
        self.digests: dict[int, tuple[object, int]] = {}  # CHECK_REUSE only.

    def _check_reuse(self, body: dict[str, Any]) -> None:
        for key, value in body.items():
            seen = self.digests.get(id(value))
            if seen is not None and seen[0] is value and _digest(value) != seen[1]:
                raise AssertionError(f"view value {key!r} was edited in place after it was published")

    def frames(self, session: Session, body: dict[str, Any], kind: str = "zone") -> tuple[Frame, Frame | None]:
        """The full frame, and the delta when it's smaller (no side effects)."""
        revision = session.view_revision + 1
        full = Frame("view", {"rev": revision, "kind": kind, "body": body})
        delta = None
        if (self.previous is not None and self.previous["kind"] == kind
                and self.previous["body"].get("viewport") == body.get("viewport")
                and self.previous["body"].get("sector") == body.get("sector")
                and self.previous["body"].get("scope") == body.get("scope")):
            measure = Measure()
            measure.memo.update(self.carry)
            self.measure = measure
            # Kind is equal and the document has just these two keys.
            # Keep the measured list itself so _payload can reuse its
            # exact wire size instead of encoding a second copy.
            ops = _changes(self.previous["body"], body, "/body", measure)
            candidate = Frame("delta", {"rev": revision, "base": session.view_revision, "ops": ops})
            if len(ops) <= 256 and _payload(candidate, measure) < _payload(full, measure):
                delta = candidate
        return full, delta

    def publish(self, session: Session, body: dict[str, Any], tick: int,
                kind: str = "zone") -> bool:
        """Take ownership of a snapshot whose nested arrays stay immutable."""
        document = {"kind": kind, "body": body}
        if CHECK_REUSE:
            self._check_reuse(body)
        if document == self.previous and not session.needs_full_view:
            return False
        self.measure = None
        full, delta = self.frames(session, body, kind)
        if session.publish_view(full, delta, tick):
            self.previous = {"kind": kind, "body": body}
            memo = self.measure.memo if self.measure is not None and not self.measure.nonfinite else {}
            self.carry = {id(value): memo[id(value)] for value in body.values()
                          if id(value) in memo and memo[id(value)][0] is value}
            for key in ("tiles", "remembered"):
                grid = body.get(key)
                if isinstance(grid, list):
                    self.carry.update((id(row), memo[id(row)]) for row in grid if id(row) in memo)
            if CHECK_REUSE:
                self.digests = {id(value): (value, _digest(value)) for value in body.values()
                                if isinstance(value, (list, dict))}
            self.measure = None
            return True
        self.measure = None
        return False
