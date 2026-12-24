# usage tracking, so the numbers for this project are real and not guesses.
#
# saves one small record per event (summary, quiz, answer, rating). never saves
# lecture text, filenames, or API keys -- just counts and timings, plus a hash
# of the text so the same lecture doesn't get counted twice.
#
# goes to mongo if MONGODB_URI is set, otherwise a local file. streamlit cloud
# wipes local files whenever it restarts, so the deployed app needs mongo.

import hashlib
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

log = logging.getLogger(__name__)


def lecture_id(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()[:16]


class FileStore:
    def __init__(self, path="usage.jsonl"):
        self.path = Path(path)

    def add(self, event: dict):
        with self.path.open("a") as f:
            f.write(json.dumps(event) + "\n")

    def all(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text().splitlines() if line.strip()]


class MongoStore:
    def __init__(self, uri: str):
        from pymongo import MongoClient

        self.events = MongoClient(uri, serverSelectionTimeoutMS=4000)["lectureai"]["events"]

    def add(self, event: dict):
        self.events.insert_one(dict(event))

    def all(self) -> list[dict]:
        return list(self.events.find({}, {"_id": 0}))


class Metrics:
    def __init__(self, store):
        self.store = store

    def log(self, kind: str, **data):
        # if tracking breaks, the app should still work
        try:
            self.store.add({"kind": kind, "at": datetime.now(timezone.utc).isoformat(), **data})
        except Exception:
            log.exception("couldn't save usage event")

    # None means the store is down, which isn't the same as zero events
    def events(self) -> list[dict] | None:
        try:
            return self.store.all()
        except Exception:
            log.exception("couldn't read usage events")
            return None


# runs on my API key in the last 24 hours, for the daily cap
def runs_last_day(events: list[dict]) -> int:
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    return sum(e["kind"] in ("summary", "quiz") and e.get("shared_key", False) and e["at"] >= since for e in events)


# totals for the stats tab. the built-in sample doesn't count as a lecture since
# anyone clicking around would inflate it, and my own sessions are split out so i
# don't count myself as a user.
def summarize_usage(events: list[dict]) -> dict:
    real = [e for e in events if e.get("source") != "sample"]
    runs = [e for e in real if e["kind"] in ("summary", "quiz")]
    answers = [e for e in real if e["kind"] == "answer"]
    ratings = [e for e in real if e["kind"] == "rating"]
    times = [e["seconds"] for e in runs]
    pages = {e["lecture"]: e.get("pages", 0) for e in runs}
    return {
        "lectures": len(pages),
        "pages": sum(pages.values()),
        "summaries": sum(e["kind"] == "summary" for e in runs),
        "questions": sum(e.get("questions", 0) for e in runs),
        "answers": len(answers),
        "accuracy": sum(e["correct"] for e in answers) / len(answers) if answers else None,
        "median_seconds": median(times) if times else None,
        "sessions": len({e["session"] for e in runs}),
        "other_sessions": len({e["session"] for e in runs if not e.get("owner")}),
        "ratings": len(ratings),
        "helpful": sum(e["helpful"] for e in ratings) / len(ratings) if ratings else None,
        "sample_runs": sum(e.get("source") == "sample" and e["kind"] in ("summary", "quiz") for e in events),
    }
