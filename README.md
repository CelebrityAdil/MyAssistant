# MyAssistant

A lightweight local AI-style assistant that can:

- Organize **daily routines** from plain-text notes.
- Read simple JSON-based **emails**.
- Detect meeting requests and **schedule meetings** while avoiding conflicts.

## Quick start

```bash
python3 assistant_agent.py \
  --routine-notes $'7am workout\n9:30am deep work\nstandup with team at 10:00am\nReview OKRs'
```

The script reads emails from `data/inbox.json` and writes scheduled events to `data/calendar.json`.

## Input format

### Inbox (`data/inbox.json`)

```json
[
  {
    "from": "manager@company.com",
    "subject": "Weekly project sync meeting",
    "body": "Can we do a meeting tomorrow at 2pm for 45 min?"
  }
]
```

### Calendar (`data/calendar.json`)

The calendar is a list of meetings written by the script:

```json
[
  {
    "title": "Weekly project sync meeting",
    "meeting_date": "2026-04-02",
    "start_time": "14:00",
    "duration_minutes": 45,
    "attendees": ["manager@company.com"],
    "source": "email"
  }
]
```

## Notes

This implementation is intentionally local and simple as a foundation. It can be extended to integrate real email/calendar APIs.
