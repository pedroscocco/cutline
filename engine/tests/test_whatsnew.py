"""What's new: entries newest first, joined to the reports they resolve."""

import json
from datetime import date

import pytest

from cutline import reports, whatsnew


@pytest.fixture
def notes(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsnew, "DIR", tmp_path)
    monkeypatch.setattr(whatsnew, "ENTRIES", tmp_path / "entries.json")
    (tmp_path / "shot.jpg").write_bytes(b"jpg")
    found = {"r1": {"note": "Please let me   change the start", "occurred_at": "2026-11-15T00:21:36+00:00",
                    "status": "done", "resolution": "Done."}}

    def detail(i):
        if i not in found:
            raise reports.ReportError("no such report")
        return found[i]
    monkeypatch.setattr(reports, "detail", detail)
    return tmp_path


def test_newest_first_with_the_riders_report(notes):
    whatsnew.add("Older", ["a"], when=date(2026, 11, 14))
    whatsnew.add("Change the start", ["b"], image="shot.jpg", report_ids=["r1", "gone"],
                 when=date(2026, 11, 15))
    out = whatsnew.listing()
    assert out["latest"] == "2026-11-15-change-the-start"
    first = out["entries"][0]
    assert first["image_url"] == "/v1/whats-new/shot.jpg"
    assert first["reports"] == [{"id": "r1", "filed": "2026-11-15", "note": "Please let me change the start",
                                 "status": "done", "resolution": "Done."}]  # unknown reports are skipped
    assert out["entries"][1]["image_url"] is None


def test_an_image_must_be_in_the_folder_and_ids_are_unique(notes):
    with pytest.raises(whatsnew.WhatsNewError):
        whatsnew.add("Bad", ["x"], image="../secret.jpg")
    whatsnew.add("Same", ["x"], entry_id="one")
    with pytest.raises(whatsnew.WhatsNewError):
        whatsnew.add("Same", ["x"], entry_id="one")
    with pytest.raises(whatsnew.WhatsNewError):
        whatsnew.image("../entries.json")


def test_the_committed_entries_are_valid():
    data = json.loads(whatsnew.ENTRIES.read_text())
    ids = [e["id"] for e in data["entries"]]
    assert len(ids) == len(set(ids))
    for e in data["entries"]:
        assert e["title"] and 1 <= len(e["points"]) <= 5
        if e.get("image"):
            assert (whatsnew.DIR / e["image"]).exists(), e["image"]
