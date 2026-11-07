import pytest

from cutline import saved
from cutline.ops import call_op
from cutline.ops.common import ResolveError, resolve_location

WORK = {"name": "Work", "icon": "work", "lat": 51.5282, "lon": -0.1337, "label": "Euston station", "sub": "Euston Road"}


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(saved, "STORE", tmp_path / "saved_places.json")


def test_save_edit_and_remove():
    made = call_op("save_place", WORK)
    assert made["id"].startswith("p-") and made["icon"] == "work"
    edited = call_op("save_place", WORK | {"place_id": made["id"], "name": "Office", "icon": "star"})
    assert edited["id"] == made["id"] and edited["name"] == "Office"
    assert [p["name"] for p in call_op("list_saved_places")["places"]] == ["Office"]
    call_op("remove_saved_place", {"place_id": made["id"]})
    assert call_op("list_saved_places")["places"] == []


def test_names_are_unique_and_places_stay_in_london():
    call_op("save_place", WORK)
    with pytest.raises(ResolveError):
        call_op("save_place", WORK | {"name": "work"})
    with pytest.raises(ResolveError):
        call_op("save_place", WORK | {"name": "Brighton", "lat": 50.82, "lon": -0.14})


def test_a_saved_name_works_wherever_a_place_is_asked_for():
    call_op("save_place", WORK)
    hit = resolve_location("  WORK ")
    assert hit["resolved_by"] == "saved place" and (hit["lat"], hit["lon"]) == (WORK["lat"], WORK["lon"])


def test_unknown_icons_and_ids_are_refused():
    with pytest.raises(Exception):
        call_op("save_place", WORK | {"icon": "skull"})
    with pytest.raises(ResolveError):
        call_op("remove_saved_place", {"place_id": "p-000000000000"})
