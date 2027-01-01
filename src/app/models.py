"""API shapes. The frontend types are generated from these."""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, Field

Mood = Literal["sleeping", "happy", "restless", "crying", "inconsolable", "feeding", "none"]


class Feed(BaseModel):
    id: int
    at: int
    ml: int
    minutes: int | None


class MoodEntry(BaseModel):
    id: int
    at: int
    mood: Mood


class MoodSpan(MoodEntry):
    until: int | None  # None: still going


class Day(BaseModel):
    date: dt.date
    today: dt.date
    tz: str
    now: int
    start: int
    end: int
    feeds: list[Feed]
    moods: list[MoodSpan]
    current: MoodEntry | None
    last_ml: int | None


class When(BaseModel):
    """Wall-clock input. Nothing given means now; a time alone means its latest past occurrence."""

    date: dt.date | None = None
    time: dt.time | None = None


class NewFeed(When):
    ml: int = Field(ge=1, le=999)
    minutes: int | None = Field(default=None, ge=1, le=180)


class FeedPatch(When):
    ml: int | None = Field(default=None, ge=1, le=999)


class NewMood(When):
    mood: Mood


class MoodPatch(When):
    mood: Mood | None = None


class MoodAdded(BaseModel):
    entry: MoodEntry
    replaced: MoodEntry | None  # the entry that started in the same minute, if any
