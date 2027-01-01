"""All reads and writes of feeds and moods."""

from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app import clock
from app.db import tx
from app.models import Day, Feed, Mood, MoodAdded, MoodEntry, MoodSpan, When

LABELS: dict[str, str] = {
    "sleeping": "sleeping",
    "happy": "awake happy",
    "restless": "awake restless",
    "crying": "awake crying",
    "inconsolable": "inconsolable",
    "feeding": "feeding",
}


class NotFound(Exception):
    pass


class Conflict(Exception):
    pass


class Invalid(Exception):
    pass


def _resolve(when: When, tz: ZoneInfo, current: int | None = None) -> int:
    """Turn wall-clock input into an instant. `current` is the instant being edited."""
    now = clock.now_minute()
    if when.date is None and when.time is None:
        return now if current is None else current
    base = now if current is None else current
    local = datetime.fromtimestamp(base, tz)
    day = when.date or local.date()
    time = when.time or local.time()
    at = clock.to_epoch(day, time, tz)
    if current is None and when.date is None and at > now:
        at = clock.to_epoch(day - timedelta(days=1), time, tz)
    if at > now:
        raise Invalid("That time is in the future")
    return at


def _feed(conn: sqlite3.Connection, feed_id: int) -> Feed:
    row = conn.execute("SELECT id, at, ml, minutes FROM feeds WHERE id = ?", (feed_id,)).fetchone()
    if row is None:
        raise NotFound("No such feed. It may have been deleted on the other phone.")
    return Feed(**dict(row))


def _mood(conn: sqlite3.Connection, mood_id: int) -> MoodEntry:
    row = conn.execute("SELECT id, at, mood FROM moods WHERE id = ?", (mood_id,)).fetchone()
    if row is None:
        raise NotFound("No such mood. It may have been deleted on the other phone.")
    return MoodEntry(**dict(row))


def _resume_mood(conn: sqlite3.Connection, start: int) -> Mood:
    """Walk past feeding starts to the last mood that was running before them."""
    row = conn.execute(
        "SELECT mood FROM moods WHERE at <= ? AND mood != 'feeding' ORDER BY at DESC LIMIT 1",
        (start,),
    ).fetchone()
    return row["mood"] if row else "none"


def _feed_covers(conn: sqlite3.Connection, at: int, feed_id: int) -> bool:
    """Is `at` strictly inside another timed feed's window?"""
    return (
        conn.execute(
            "SELECT 1 FROM feeds WHERE minutes IS NOT NULL AND id != ? "
            "AND at - minutes * 60 < ? AND at > ? LIMIT 1",
            (feed_id, at, at),
        ).fetchone()
        is not None
    )


def _add_feeding_mood(
    conn: sqlite3.Connection,
    feed_id: int,
    start: int,
    end: int,
    old_window: tuple[int, int] | None = None,
) -> None:
    """Log feeding from start to end, resuming the mood that was running before it."""
    query = "SELECT 1 FROM moods WHERE feed_id IS NULL AND at >= ? AND at < ? AND mood != 'feeding'"
    params: list[int] = [start, end]
    if old_window is not None:
        query += " AND (at < ? OR at >= ?)"
        params.extend(old_window)
    conflict = conn.execute(query + " LIMIT 1", params).fetchone()
    if conflict:
        raise Conflict(
            "A mood was already logged during that feed. Adjust the feed time or remove it first."
        )
    resume = _resume_mood(conn, start)
    conn.execute(
        "DELETE FROM moods WHERE feed_id IS NOT NULL AND at >= ? AND at < ? "
        "AND (mood != 'feeding' OR feed_id = ?)",
        (start, end, feed_id),
    )
    if conn.execute("SELECT 1 FROM moods WHERE at = ?", (start,)).fetchone() is None:
        conn.execute(
            "INSERT INTO moods (at, mood, feed_id) VALUES (?, 'feeding', ?)", (start, feed_id)
        )
    if conn.execute(
        "SELECT 1 FROM moods WHERE at = ?", (end,)
    ).fetchone() is None and not _feed_covers(conn, end, feed_id):
        conn.execute(
            "INSERT INTO moods (at, mood, feed_id) VALUES (?, ?, ?)", (end, resume, feed_id)
        )


def _ensure_feed_moods(conn: sqlite3.Connection) -> None:
    """Restore any feed mood row another feed's edit or delete may have removed."""
    feeds = conn.execute(
        "SELECT id, at, minutes FROM feeds WHERE minutes IS NOT NULL ORDER BY at, id"
    ).fetchall()
    for feed in feeds:
        end = feed["at"]
        start = end - feed["minutes"] * 60
        if conn.execute("SELECT 1 FROM moods WHERE at = ?", (start,)).fetchone() is None:
            conn.execute(
                "INSERT INTO moods (at, mood, feed_id) VALUES (?, 'feeding', ?)",
                (start, feed["id"]),
            )
        if conn.execute("SELECT 1 FROM moods WHERE at = ?", (end,)).fetchone() is None and not (
            _feed_covers(conn, end, feed["id"])
        ):
            conn.execute(
                "INSERT INTO moods (at, mood, feed_id) VALUES (?, ?, ?)",
                (end, _resume_mood(conn, start), feed["id"]),
            )


def add_feed(
    conn: sqlite3.Connection,
    tz: ZoneInfo,
    ml: int,
    when: When,
    minutes: int | None = None,
) -> Feed:
    with tx(conn):
        at = _resolve(when, tz)
        cur = conn.execute(
            "INSERT INTO feeds (at, ml, minutes) VALUES (?, ?, ?)", (at, ml, minutes)
        )
        assert cur.lastrowid is not None
        if minutes is not None:
            _add_feeding_mood(conn, cur.lastrowid, at - minutes * 60, at)
        return _feed(conn, cur.lastrowid)


def edit_feed(
    conn: sqlite3.Connection, tz: ZoneInfo, feed_id: int, ml: int | None, when: When
) -> Feed:
    with tx(conn):
        old = _feed(conn, feed_id)
        at = _resolve(when, tz, old.at)
        conn.execute(
            "UPDATE feeds SET at = ?, ml = ? WHERE id = ?",
            (at, old.ml if ml is None else ml, feed_id),
        )
        if old.minutes is not None and at != old.at:
            old_start = old.at - old.minutes * 60
            conn.execute("DELETE FROM moods WHERE feed_id = ?", (feed_id,))
            _add_feeding_mood(
                conn,
                feed_id,
                at - old.minutes * 60,
                at,
                (old_start, old.at),
            )
            _ensure_feed_moods(conn)
        return _feed(conn, feed_id)


def delete_feed(conn: sqlite3.Connection, feed_id: int) -> None:
    with tx(conn):
        feed = _feed(conn, feed_id)
        conn.execute("DELETE FROM feeds WHERE id = ?", (feed_id,))
        if feed.minutes is not None:
            _ensure_feed_moods(conn)


def add_mood(conn: sqlite3.Connection, tz: ZoneInfo, mood: Mood, when: When) -> MoodAdded:
    """A second tap within the same minute corrects the first one."""
    with tx(conn):
        at = _resolve(when, tz)
        row = conn.execute("SELECT id, at, mood, feed_id FROM moods WHERE at = ?", (at,)).fetchone()
        if row is not None and row["feed_id"] is not None:
            raise Conflict("That minute belongs to a feed. Edit or delete the feed instead.")
        replaced = MoodEntry(**dict(row)) if row else None
        conn.execute("DELETE FROM moods WHERE at = ?", (at,))
        cur = conn.execute("INSERT INTO moods (at, mood) VALUES (?, ?)", (at, mood))
        assert cur.lastrowid is not None
        return MoodAdded(entry=_mood(conn, cur.lastrowid), replaced=replaced)


def _reject_feed_mood(conn: sqlite3.Connection, mood_id: int) -> None:
    row = conn.execute("SELECT feed_id FROM moods WHERE id = ?", (mood_id,)).fetchone()
    if row is None:
        raise NotFound("No such mood. It may have been deleted on the other phone.")
    if row["feed_id"] is not None:
        raise Conflict("This mood belongs to a feed. Edit or delete the feed instead.")


def edit_mood(
    conn: sqlite3.Connection, tz: ZoneInfo, mood_id: int, mood: Mood | None, when: When
) -> MoodEntry:
    with tx(conn):
        old = _mood(conn, mood_id)
        _reject_feed_mood(conn, mood_id)
        at = _resolve(when, tz, old.at)
        if conn.execute("SELECT 1 FROM moods WHERE at = ? AND id != ?", (at, mood_id)).fetchone():
            raise Conflict("Another mood already starts at that minute")
        conn.execute(
            "UPDATE moods SET at = ?, mood = ? WHERE id = ?", (at, mood or old.mood, mood_id)
        )
        return _mood(conn, mood_id)


def delete_mood(conn: sqlite3.Connection, mood_id: int) -> None:
    with tx(conn):
        _mood(conn, mood_id)
        _reject_feed_mood(conn, mood_id)
        conn.execute("DELETE FROM moods WHERE id = ?", (mood_id,))


def _spans(conn: sqlite3.Connection, start: int, end: int) -> list[MoodSpan]:
    """Moods overlapping [start, end), including the one already running at `start`."""
    rows = conn.execute(
        "SELECT id, at, mood, until FROM ("
        "  SELECT id, at, mood, LEAD(at) OVER (ORDER BY at) AS until FROM moods"
        ") WHERE mood != 'none' AND at < ? AND (until IS NULL OR until > ?) ORDER BY at",
        (end, start),
    )
    return [MoodSpan(**dict(r)) for r in rows]


def read_day(conn: sqlite3.Connection, tz: ZoneInfo, day: date | None) -> Day:
    now = clock.now_minute()
    today = clock.local_date(now, tz)
    day = min(day or today, today)
    start, end = clock.day_bounds(day, tz)
    conn.execute("BEGIN")  # one consistent snapshot
    try:
        feeds = [
            Feed(**dict(r))
            for r in conn.execute(
                "SELECT id, at, ml, minutes FROM feeds WHERE at >= ? AND at < ? ORDER BY at, id",
                (start, end),
            )
        ]
        latest = conn.execute("SELECT id, at, mood FROM moods ORDER BY at DESC LIMIT 1").fetchone()
        last = conn.execute("SELECT ml FROM feeds ORDER BY at DESC, id DESC LIMIT 1").fetchone()
        moods = _spans(conn, start, end)
    finally:
        conn.execute("COMMIT")
    return Day(
        date=day,
        today=today,
        tz=str(tz),
        now=now,
        start=start,
        end=end,
        feeds=feeds,
        moods=moods,
        current=MoodEntry(**dict(latest)) if latest and latest["mood"] != "none" else None,
        last_ml=last["ml"] if last else None,
    )


def export_csv(conn: sqlite3.Connection, tz: ZoneInfo, first: date, last: date) -> str:
    """Both dates included. Times are local, with offset so they stay unambiguous."""
    if last < first:
        raise Invalid("'To' is before 'From'")
    start, end = clock.day_bounds(first, tz)[0], clock.day_bounds(last, tz)[1]

    def stamp(at: int) -> str:
        return datetime.fromtimestamp(at, tz).isoformat(sep=" ", timespec="minutes")

    rows: list[tuple[int, list[str]]] = [
        (r["at"], ["food", stamp(r["at"]), "", str(r["ml"]), ""])
        for r in conn.execute("SELECT at, ml FROM feeds WHERE at >= ? AND at < ?", (start, end))
    ]
    rows += [
        (s.at, ["mood", stamp(s.at), stamp(s.until) if s.until else "", "", LABELS[s.mood]])
        for s in _spans(conn, start, end)
    ]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(["type", "start", "end", "ml", "mood"])
    writer.writerows(row for _, row in sorted(rows, key=lambda r: r[0]))
    return out.getvalue()
