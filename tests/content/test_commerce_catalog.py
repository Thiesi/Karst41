"""Canonical numeric tables and the user-approved S12 -> S25 handoff."""

import json
from pathlib import Path
import re

from karst41.content.loader import load_content
from karst41.content.validate import validate


def test_every_catalog_item_loads_and_canonical_numbers_match(repo_root: Path) -> None:
    tree=load_content(repo_root/"src/karst41/content")
    assert validate(tree)==[]
    design=(repo_root/"docs/design/00-game-design.md").read_text(encoding="utf-8")
    schedule=design.split("### 17.1 ",1)[1].split("### 17.2 ",1)[0]
    ids=set(re.findall(r"^\| `(\w+)`",schedule,re.MULTILINE))
    ids={i for i in ids if not i.startswith(("hymn_","dis_","apt_"))}
    assert ids <= tree.items.keys()
    assert len([v for v in tree.vendors.values() if not v.relay])==29  # Halo, Hub, pharmacy and the apple stall.
    dispensary=tree.vendors["sablier-pharmacy"]
    assert not dispensary.clinic
    assert dispensary.stock==tree.vendors["sablier-clinic"].stock[:6]
    assert {v.relay for v in tree.vendors.values() if v.relay}==set(tree.relays)
    assert tree.items["wpn_halvard_hv7"].base_price==340
    assert tree.items["wpn_halvard_hv7"].weapon.ammo=="ammo_5x"
    assert tree.items["wpn_kestrel_baton"].weight==.9
    assert tree.items["arm_wake_coverall"].armour.armour.chemical==4
    assert tree.items["con_sablier_trauma_kit"].consumable.use_seconds==2
    assert tree.items["item_rig_portable_ow_brick"].implant.rig_slots==3
    assert tree.items["drug_sablier_focus"].drug.duration==120
    from karst41.server.items import availability
    for item in tree.items.values():
        if item.consumable and any(key in item.consumable.effects for key in
                                  ("end_chemical_dot", "recharge_cell", "dark_sight")):
            assert not availability(item), item.id


def test_s25_cannot_ship_a_zone_without_activating_its_deferred_commerce(repo_root: Path) -> None:
    tree=load_content(repo_root/"src/karst41/content")
    # This test deliberately becomes a gate when S25's maps are added. Its
    # authoring members must then be activated and anchored in those maps.
    for vendor in tree.vendors.values():
        if vendor.zone in tree.zones:
            assert tree.active("vendors",vendor.id), f"S25 must activate {vendor.id} in {vendor.zone}"
            assert vendor.object_id, f"S25 must anchor {vendor.id}"
            assert any(o.id==vendor.object_id and o.params.get("vendor")==vendor.id
                       for o in tree.zones[vendor.zone].meta.objects)
    halls=("spire-atrium","vatside-clinics","tramyard-depots","core-precinct",
           "sink-terraces","oldworks-drop","chapel-nave","scour-landing")
    for zone in (*halls,"tramyard-market","core-tram-hub"):
        if zone in tree.zones:
            assert any(o.kind=="bank" for o in tree.zones[zone].meta.objects), f"S25 must place the bank in {zone}"
            if zone in halls:
                assert any(o.params.get("vendor")=="sablier-clinic" for o in tree.zones[zone].meta.objects), f"S25 must place the clinic in {zone}"
    assert "tramyard-market" not in tree.zones or tree.active("vendors","kestrel-depot")


def test_catalog_authoring_is_reproducible(repo_root: Path) -> None:
    from scripts.build_catalog import tables, number
    text=(repo_root/"docs/design/00-game-design.md").read_text(encoding="utf-8").split("### 17.1 ",1)[1].split("### 17.2 ",1)[0]
    tree=load_content(repo_root/"src/karst41/content")
    for _, row in tables(text):
        item=tree.items.get(row["ID"])
        if not item: continue
        if "Price" in row: assert item.base_price==int(number(row["Price"]))
        if "Wt" in row: assert item.weight==number(row["Wt"])
        if "Dmg" in row: assert item.weapon.damage==int(number(row["Dmg"]))


def test_319_the_rows_house_drinks_and_bar_vendors_match_canon(repo_root: Path) -> None:
    """Game design 17.1 and the vendor table (owner: demo + shock -10, #319 7264119386)."""
    tree=load_content(repo_root/"src/karst41/content")
    drinks={"con_row_amber":("Upstairs Amber","Upstairs (Sodium Row)",15,30),
            "con_row_shift":("Long Shift Lager","The Long Shift (Sodium Row)",10,8),
            "con_row_low_note":("Low Note","The Quarter Tone (Sodium Row)",10,15),
            "con_row_tally":("The Tally","The Clause (Sodium Row)",5,5),
            "con_row_coolant":("Coolant","Spare Parts (Sodium Row)",10,12)}
    for iid,(name,maker,stamina,price) in drinks.items():
        item=tree.items[iid]
        assert (item.name,item.maker,item.class_,item.tier,item.base_price)==(name,maker,"consumable",1,price), iid
        assert item.consumable.effects=={"stamina":stamina,"shock":-10}, iid
        assert item.consumable.cooldown_class=="food", iid
    bars={"row-upstairs":("Upstairs","con_row_amber"),"row-long-shift":("The Long Shift","con_row_shift"),
          "row-quarter-tone":("The Quarter Tone","con_row_low_note"),"row-clause":("The Clause","con_row_tally"),
          "row-spare-parts":("Spare Parts","con_row_coolant")}
    for vid,(name,drink) in bars.items():
        vendor=tree.vendors[vid]
        assert (vendor.name,vendor.zone,vendor.tier)==(name,"sodium-row","list"), vid
        assert [s.item for s in vendor.stock]==[drink,"con_kestrel_ration"], vid
    design=(repo_root/"docs/design/00-game-design.md").read_text(encoding="utf-8")
    for vid,(name,drink) in bars.items():
        assert f"| {name} | Sodium Row | `{drink}`, `con_kestrel_ration` | list |" in design, vid
