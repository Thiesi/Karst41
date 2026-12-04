"""#316 batch 2, item 2 (technical lead 7424706099, amended 7424953947).

Raw control ids reached players as labels: `relay_open` and
`relay_vendor_lock` in 16 relay cores (uplink read "Relay terminal
override"), and three story-arc controls in lat-dispatch and
lat-outworks-seal. Every relay core now names the two controls the same
way (the presentation lead accepted the words), the relay help lines use
the row's verb, and the validator rejects a label equal to its own id when
that id holds `_` or `-`.
"""

from dataclasses import replace
from pathlib import Path

from karst41.content.loader import load_content
from karst41.content.validate import validate
from karst41.server.protocol import Frame
from tests.character_helpers import act
from tests.server.test_relay_engine import content, relay_game  # noqa: F401

ROOT = Path(__file__).parents[2]
RELAY_WORDS = {"relay_open": "Relay override", "relay_vendor_lock": "Relay vendor lock"}
STORY_WORDS = {("lat-dispatch", "dispatch-mute-1s"): "Dispatcher mute",
               ("lat-dispatch", "unmoored-mirror"): "City terminal mirror",
               ("lat-dispatch", "convoy-route"): "Convoy route",
               ("lat-outworks-seal", "shaft-door-east"): "East shaft door",
               ("lat-outworks-seal", "seal-blast-door"): "Seal blast door"}
RAW = "the label is the raw control id"


def labels(tree):
    return {(core.id, control.id): control.label
            for core in tree.cores.values() for room in core.rooms for control in room.controls}


def test_every_relay_core_names_both_controls_the_same_way():
    shown = labels(load_content(ROOT/"src/karst41/content"))
    relays = sorted({core for core, control in shown if control == "relay_open"})
    assert len(relays) == 17 and all(core.startswith("lat-relay-") for core in relays)
    for core in relays:
        for control, words in RELAY_WORDS.items():
            assert shown[(core, control)] == words, (core, control)


def test_the_story_controls_use_their_ruled_words():
    shown = labels(load_content(ROOT/"src/karst41/content"))
    assert {key: shown[key] for key in STORY_WORDS} == STORY_WORDS


def test_no_shipped_control_label_is_its_raw_id():
    tree = load_content(ROOT/"src/karst41/content")
    assert not [str(p) for p in validate(tree) if RAW in str(p)]


def test_a_label_equal_to_an_id_with_a_separator_fails_validation():
    tree = load_content(ROOT/"src/karst41/content")
    core = tree.cores["lat-relay-mile"]

    def relabel(control_id: str, label: str):
        rooms = tuple(replace(room, controls=tuple(replace(c, label=label) if c.id == control_id else c
                                                   for c in room.controls)) for room in core.rooms)
        tree.cores[core.id] = replace(core, rooms=rooms)
        return [str(p) for p in validate(tree) if RAW in str(p)]

    assert any("relay_open" in p for p in relabel("relay_open", "relay_open"))
    assert any("relay_vendor_lock" in p for p in relabel("relay_vendor_lock", "relay_vendor_lock"))
    assert relabel("relay_open", "Relay override") == []


def test_the_relay_help_lines_name_the_rows_verb_and_words(relay_game):
    game, holder, runner, _ = relay_game
    owner = game.core.relays
    owner.start(holder.session, "cold-chain")
    claim = next(iter(owner.claims.active.values()))
    since = len(runner.session.log_ring)
    owner.support(runner.session, claim.id)
    said = [line["text"] for line in list(runner.session.log_ring)[since:]]
    assert "Runner support accepted. Flip the relay override in this core for this claim." in said
    act(game, runner, Frame("key", {"k": "e", "t": 0}))
    game.step(10)
    body = owner.views.body(runner.session, owner.views.menus[runner.session.id])
    text = repr(body)
    assert "S supports the selected named claim. Flip the relay override in its core." in text
    assert "relay_open" not in text
