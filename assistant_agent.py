"""MyAssistant: simple AI-style executive assistant workflow.

Features
- Summarize a user's daily routine from natural language notes.
- Read emails from a local JSON inbox and extract meeting requests.
- Schedule meetings into a local JSON calendar.

This is intentionally local/offline and designed as a starting point that can later be
connected to real providers (Google Calendar, Outlook, Gmail, etc.).
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, asdict
from datetime import date, datetime, time
from pathlib import Path
from typing import Iterable, List


TIME_AMPM_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", re.IGNORECASE)
TIME_24H_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


@dataclass
class Meeting:
    title: str
    meeting_date: str  # YYYY-MM-DD
    start_time: str  # HH:MM
    duration_minutes: int
    attendees: list[str]
    source: str


class DailyAssistant:
    def __init__(self, inbox_path: Path, calendar_path: Path) -> None:
        self.inbox_path = inbox_path
        self.calendar_path = calendar_path
        self.calendar_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.calendar_path.exists():
            self._write_calendar([])

    def summarize_daily_routine(self, notes: str) -> str:
        lines = [ln.strip(" -\t") for ln in notes.splitlines() if ln.strip()]
        if not lines:
            return "I couldn't find any routine details. Share a few tasks with times."

        tasks = []
        no_time = []
        for line in lines:
            parsed_time = _extract_time(line)
            clean_line = line.rstrip(". ")
            if parsed_time:
                tasks.append((parsed_time, clean_line))
            else:
                no_time.append(clean_line)

        tasks.sort(key=lambda t: t[0])

        response = ["Here is your structured daily routine:"]
        for parsed, task in tasks:
            response.append(f"- {parsed.strftime('%I:%M %p')}: {task}")

        if no_time:
            response.append("\nTasks without clear time:")
            for task in no_time:
                response.append(f"- {task}")

        response.append("\nTip: add specific start times so I can auto-schedule each item.")
        return "\n".join(response)

    def read_emails_and_propose_meetings(self) -> list[Meeting]:
        inbox = self._read_json(self.inbox_path, default=[])
        proposals: list[Meeting] = []

        for msg in inbox:
            subject = msg.get("subject", "")
            body = msg.get("body", "")
            sender = msg.get("from", "unknown@sender")
            text = f"{subject}\n{body}".lower()

            if not any(k in text for k in ("meeting", "call", "sync", "discussion")):
                continue

            day = _extract_date(text) or date.today()
            start = _extract_time(text) or time(10, 0)
            duration = _extract_duration_minutes(text) or 30
            title = subject.strip() or "Email follow-up meeting"

            proposals.append(
                Meeting(
                    title=title,
                    meeting_date=day.isoformat(),
                    start_time=start.strftime("%H:%M"),
                    duration_minutes=duration,
                    attendees=[sender],
                    source="email",
                )
            )

        return proposals

    def schedule_meetings(self, meetings: Iterable[Meeting]) -> list[Meeting]:
        existing = [Meeting(**m) for m in self._read_json(self.calendar_path, default=[])]
        scheduled = []

        for meeting in meetings:
            if not self._has_conflict(existing, meeting):
                existing.append(meeting)
                scheduled.append(meeting)

        self._write_calendar(existing)
        return scheduled

    def _has_conflict(self, existing: list[Meeting], new: Meeting) -> bool:
        new_start = _dt(new.meeting_date, new.start_time)
        new_end = _add_minutes(new_start, new.duration_minutes)

        for m in existing:
            if m.meeting_date != new.meeting_date:
                continue
            start = _dt(m.meeting_date, m.start_time)
            end = _add_minutes(start, m.duration_minutes)
            overlap = not (new_end <= start or new_start >= end)
            if overlap:
                return True
        return False

    def _read_json(self, path: Path, default):
        if not path.exists():
            return default
        return json.loads(path.read_text(encoding="utf-8"))

    def _write_calendar(self, meetings: list[Meeting]) -> None:
        payload = [asdict(m) if isinstance(m, Meeting) else m for m in meetings]
        self.calendar_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def _extract_duration_minutes(text: str) -> int | None:
    minutes = re.search(r"(\d{1,3})\s*min", text)
    if minutes:
        return int(minutes.group(1))

    hours = re.search(r"(\d{1,2})\s*hour", text)
    if hours:
        return int(hours.group(1)) * 60
    return None


def _extract_date(text: str) -> date | None:
    iso = re.search(r"\b(20\d{2}-\d{2}-\d{2})\b", text)
    if iso:
        return datetime.strptime(iso.group(1), "%Y-%m-%d").date()

    if "tomorrow" in text:
        return date.fromordinal(date.today().toordinal() + 1)
    if "today" in text:
        return date.today()
    return None


def _extract_time(text: str) -> time | None:
    m_ampm = TIME_AMPM_RE.search(text)
    if m_ampm:
        hour = int(m_ampm.group(1))
        minute = int(m_ampm.group(2) or 0)
        ampm = m_ampm.group(3).lower()

        if ampm == "pm" and hour != 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
        return time(hour, minute)

    m_24h = TIME_24H_RE.search(text)
    if m_24h:
        return time(int(m_24h.group(1)), int(m_24h.group(2)))

    return None


def _dt(day: str, hhmm: str) -> datetime:
    return datetime.strptime(f"{day} {hhmm}", "%Y-%m-%d %H:%M")


def _add_minutes(dt: datetime, mins: int) -> datetime:
    return dt.fromtimestamp(dt.timestamp() + mins * 60)


def main() -> None:
    parser = argparse.ArgumentParser(description="Daily routine + email + scheduling assistant")
    parser.add_argument("--inbox", default="data/inbox.json", help="Path to inbox JSON")
    parser.add_argument("--calendar", default="data/calendar.json", help="Path to calendar JSON")
    parser.add_argument("--routine-notes", default="", help="Multiline routine notes text")
    args = parser.parse_args()

    assistant = DailyAssistant(Path(args.inbox), Path(args.calendar))

    if args.routine_notes:
        print(assistant.summarize_daily_routine(args.routine_notes))
        print("\n" + "=" * 60 + "\n")

    proposals = assistant.read_emails_and_propose_meetings()
    scheduled = assistant.schedule_meetings(proposals)

    print(f"Proposed from email: {len(proposals)}")
    print(f"Scheduled without conflicts: {len(scheduled)}")
    for mtg in scheduled:
        print(f"- {mtg.meeting_date} {mtg.start_time} ({mtg.duration_minutes}m): {mtg.title}")


if __name__ == "__main__":
    main()
