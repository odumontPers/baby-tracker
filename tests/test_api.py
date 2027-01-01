from __future__ import annotations

import tomllib
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient

from app import __version__, clock
from app.config import Settings
from app.main import create_app

TZ = ZoneInfo("Europe/Brussels")


def epoch(text: str) -> int:
    return int(datetime.fromisoformat(text).replace(tzinfo=TZ).timestamp())


class Clock:
    now = epoch("2027-01-01 14:20")


@pytest.fixture
def now(monkeypatch: pytest.MonkeyPatch) -> type[Clock]:
    Clock.now = epoch("2027-01-01 14:20")
    monkeypatch.setattr(clock, "now_minute", lambda: Clock.now)
    return Clock


@pytest.fixture
def client(tmp_path: Path, now: type[Clock]) -> Iterator[TestClient]:
    with TestClient(create_app(Settings(database_path=tmp_path / "t.db"))) as c:
        yield c


def test_daily_total_starts_at_local_midnight(client: TestClient) -> None:
    client.post("/api/feeds", json={"ml": 90, "date": "2026-12-31", "time": "23:59"})
    client.post("/api/feeds", json={"ml": 100, "date": "2027-01-01", "time": "00:00"})
    client.post("/api/feeds", json={"ml": 120})
    day = client.get("/api/day").json()
    assert [f["ml"] for f in day["feeds"]] == [100, 120]
    assert day["last_ml"] == 120
    assert client.get("/api/day?date=2026-12-31").json()["feeds"][0]["ml"] == 90


def test_time_alone_means_the_latest_past_occurrence(client: TestClient) -> None:
    assert client.post("/api/feeds", json={"ml": 50, "time": "23:00"}).json()["at"] == epoch(
        "2026-12-31 23:00"
    )


def test_future_and_bad_input_are_rejected(client: TestClient) -> None:
    assert client.post("/api/feeds", json={"ml": 0}).status_code == 422
    assert client.post("/api/moods", json={"mood": "hungry"}).status_code == 422
    future = {"ml": 50, "date": "2027-01-01", "time": "15:00"}
    assert client.post("/api/feeds", json=future).status_code == 422


def test_edit_and_delete_feed(client: TestClient) -> None:
    feed = client.post("/api/feeds", json={"ml": 100}).json()
    edited = client.patch(f"/api/feeds/{feed['id']}", json={"ml": 130, "time": "09:00"}).json()
    assert (edited["ml"], edited["at"]) == (130, epoch("2027-01-01 09:00"))
    assert client.delete(f"/api/feeds/{feed['id']}").status_code == 204
    assert client.delete(f"/api/feeds/{feed['id']}").status_code == 404


def test_feed_duration_adds_feeding_mood_and_resumes_previous(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "happy", "time": "09:00"})
    feed = client.post("/api/feeds", json={"ml": 60, "minutes": 20}).json()
    day = client.get("/api/day").json()
    assert (feed["at"], feed["minutes"]) == (epoch("2027-01-01 14:20"), 20)
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), epoch("2027-01-01 14:00")),
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:20")),
        ("happy", epoch("2027-01-01 14:20"), None),
    ]
    assert day["current"]["mood"] == "happy"


def test_feed_duration_without_a_running_mood_stops_after_feeding(client: TestClient) -> None:
    client.post("/api/feeds", json={"ml": 60, "minutes": 20})
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:20")),
    ]
    assert day["current"] is None


def test_feed_duration_refuses_to_overwrite_a_logged_mood(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "crying", "time": "14:10"})
    assert client.post("/api/feeds", json={"ml": 60, "minutes": 20}).status_code == 409
    day = client.get("/api/day").json()
    assert day["feeds"] == []
    assert [(m["mood"], m["at"]) for m in day["moods"]] == [("crying", epoch("2027-01-01 14:10"))]


def test_back_to_back_feeds_keep_the_mood_from_before_feeding(
    client: TestClient, now: type[Clock]
) -> None:
    client.post("/api/moods", json={"mood": "happy", "time": "09:00"})
    client.post("/api/feeds", json={"ml": 60, "minutes": 20, "time": "14:20"})
    now.now = epoch("2027-01-01 14:21")
    client.post("/api/feeds", json={"ml": 30, "minutes": 10})
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), epoch("2027-01-01 14:00")),
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:11")),
        ("feeding", epoch("2027-01-01 14:11"), epoch("2027-01-01 14:21")),
        ("happy", epoch("2027-01-01 14:21"), None),
    ]
    assert day["current"]["mood"] == "happy"


def test_deleting_a_feed_removes_its_feeding_mood(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "happy", "time": "09:00"})
    feed = client.post("/api/feeds", json={"ml": 60, "minutes": 20}).json()
    assert client.delete(f"/api/feeds/{feed['id']}").status_code == 204
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), None)
    ]


def test_deleting_the_later_back_to_back_feed_restores_the_earlier_end(
    client: TestClient, now: type[Clock]
) -> None:
    client.post("/api/moods", json={"mood": "happy", "time": "09:00"})
    client.post("/api/feeds", json={"ml": 60, "minutes": 20, "time": "14:20"})
    now.now = epoch("2027-01-01 14:21")
    later = client.post("/api/feeds", json={"ml": 30, "minutes": 10}).json()
    assert client.delete(f"/api/feeds/{later['id']}").status_code == 204
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), epoch("2027-01-01 14:00")),
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:20")),
        ("happy", epoch("2027-01-01 14:20"), None),
    ]
    assert day["current"]["mood"] == "happy"


def test_editing_a_feed_moves_its_feeding_mood(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "happy", "time": "09:00"})
    feed = client.post("/api/feeds", json={"ml": 60, "minutes": 20}).json()
    edited = client.patch(f"/api/feeds/{feed['id']}", json={"time": "11:00"}).json()
    assert edited["at"] == epoch("2027-01-01 11:00")
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), epoch("2027-01-01 10:40")),
        ("feeding", epoch("2027-01-01 10:40"), epoch("2027-01-01 11:00")),
        ("happy", epoch("2027-01-01 11:00"), None),
    ]


def test_editing_ml_keeps_a_mood_logged_inside_the_feed_window(client: TestClient) -> None:
    feed = client.post("/api/feeds", json={"ml": 60, "minutes": 20}).json()
    client.post("/api/moods", json={"mood": "crying", "time": "14:10"})
    edited = client.patch(f"/api/feeds/{feed['id']}", json={"ml": 70}).json()
    assert edited["ml"] == 70
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:10")),
        ("crying", epoch("2027-01-01 14:10"), epoch("2027-01-01 14:20")),
    ]


def test_cannot_replace_a_feed_owned_mood(client: TestClient) -> None:
    client.post("/api/feeds", json={"ml": 60, "minutes": 20})
    assert client.post("/api/moods", json={"mood": "crying", "time": "14:00"}).status_code == 409
    assert client.post("/api/moods", json={"mood": "crying", "time": "14:20"}).status_code == 409
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:20")),
    ]


def test_cannot_edit_or_delete_feed_owned_moods(client: TestClient) -> None:
    client.post("/api/feeds", json={"ml": 60, "minutes": 20})
    feeding = client.get("/api/day").json()["moods"][0]
    url = f"/api/moods/{feeding['id']}"
    assert client.patch(url, json={"mood": "crying"}).status_code == 409
    assert client.delete(url).status_code == 409
    assert client.get("/api/day").json()["moods"][0]["mood"] == "feeding"


def test_deleting_feed_sharing_start_restores_the_other_feed_span(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "happy", "time": "09:00"})
    first = client.post("/api/feeds", json={"ml": 60, "minutes": 20}).json()
    client.post("/api/feeds", json={"ml": 30, "minutes": 20})
    assert client.delete(f"/api/feeds/{first['id']}").status_code == 204
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), epoch("2027-01-01 14:00")),
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:20")),
        ("happy", epoch("2027-01-01 14:20"), None),
    ]
    assert day["current"]["mood"] == "happy"


def test_overlapping_feeds_keep_each_feeding_span(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "happy", "time": "09:00"})
    client.post("/api/feeds", json={"ml": 60, "minutes": 20, "time": "14:20"})
    earlier = client.post("/api/feeds", json={"ml": 30, "minutes": 10, "time": "14:05"}).json()
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), epoch("2027-01-01 13:55")),
        ("feeding", epoch("2027-01-01 13:55"), epoch("2027-01-01 14:00")),
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:20")),
        ("happy", epoch("2027-01-01 14:20"), None),
    ]
    assert client.delete(f"/api/feeds/{earlier['id']}").status_code == 204
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("happy", epoch("2027-01-01 09:00"), epoch("2027-01-01 14:00")),
        ("feeding", epoch("2027-01-01 14:00"), epoch("2027-01-01 14:20")),
        ("happy", epoch("2027-01-01 14:20"), None),
    ]


def test_feed_without_duration_does_not_add_a_mood(client: TestClient) -> None:
    client.post("/api/feeds", json={"ml": 60})
    assert client.get("/api/day").json()["moods"] == []
    assert client.post("/api/feeds", json={"ml": 60, "minutes": 0}).status_code == 422


def test_patch_keeps_what_it_does_not_send(client: TestClient) -> None:
    feed = client.post("/api/feeds", json={"ml": 100, "time": "09:00"}).json()
    url = f"/api/feeds/{feed['id']}"
    assert client.patch(url, json={"ml": 130}).json() == {**feed, "ml": 130}
    moved = client.patch(url, json={"time": "08:00"}).json()
    assert (moved["ml"], moved["at"]) == (130, epoch("2027-01-01 08:00"))


def test_mood_runs_until_the_next_one_and_across_midnight(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "sleeping", "date": "2026-12-31", "time": "22:40"})
    client.post("/api/moods", json={"mood": "happy", "time": "06:00"})
    client.post("/api/moods", json={"mood": "none", "time": "07:00"})
    day = client.get("/api/day").json()
    assert [(m["mood"], m["at"], m["until"]) for m in day["moods"]] == [
        ("sleeping", epoch("2026-12-31 22:40"), epoch("2027-01-01 06:00")),
        ("happy", epoch("2027-01-01 06:00"), epoch("2027-01-01 07:00")),
    ]
    assert day["current"] is None


def test_second_tap_in_the_same_minute_replaces(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "crying"})
    added = client.post("/api/moods", json={"mood": "happy"}).json()
    assert added["replaced"]["mood"] == "crying"
    assert [m["mood"] for m in client.get("/api/day").json()["moods"]] == ["happy"]


def test_mood_edit_cannot_collide(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "sleeping", "time": "09:00"})
    other = client.post("/api/moods", json={"mood": "happy", "time": "10:00"}).json()["entry"]
    url = f"/api/moods/{other['id']}"
    assert client.patch(url, json={"time": "09:00"}).status_code == 409
    assert client.patch(url, json={"mood": "crying"}).json()["at"] == other["at"]
    assert client.delete(url).status_code == 204
    assert client.get("/api/day").json()["current"]["mood"] == "sleeping"


def test_dst_day_is_23_hours(client: TestClient, now: type[Clock]) -> None:
    now.now = epoch("2027-04-01 12:00")
    day = client.get("/api/day?date=2027-03-28").json()
    assert day["end"] - day["start"] == 23 * 3600


def test_export_covers_the_range_inclusive(client: TestClient) -> None:
    client.post("/api/moods", json={"mood": "sleeping", "date": "2026-12-30", "time": "22:00"})
    client.post("/api/feeds", json={"ml": 80, "date": "2026-12-30", "time": "23:00"})
    client.post("/api/feeds", json={"ml": 110, "date": "2026-12-31", "time": "08:00"})
    res = client.get("/api/export.csv?first=2026-12-31&last=2026-12-31")
    assert res.text.splitlines() == [
        "type,start,end,ml,mood",
        "mood,2026-12-30 22:00+01:00,,,sleeping",
        "food,2026-12-31 08:00+01:00,,110,",
    ]
    assert "attachment" in res.headers["content-disposition"]
    assert client.get("/api/export.csv?first=2027-01-01&last=2026-12-31").status_code == 422


def test_version_matches_pyproject() -> None:
    project = tomllib.loads((Path(__file__).parents[1] / "pyproject.toml").read_text())
    assert project["project"]["version"] == __version__
