from lectureai.metrics import FileStore, Metrics, lecture_id, runs_last_day, summarize_usage


def run(kind="quiz", lecture="a", session="s1", source="pdf", seconds=4.0, **kw):
    return {"kind": kind, "at": "2026-01-01", "lecture": lecture, "session": session, "source": source,
            "seconds": seconds, "pages": 10, "questions": 5 if kind == "quiz" else 0, **kw}


def test_same_lecture_counts_once():
    s = summarize_usage([run("summary"), run("quiz"), run("quiz", lecture="b")])
    assert (s["lectures"], s["pages"], s["questions"], s["summaries"]) == (2, 20, 10, 1)


def test_sample_runs_are_not_counted_as_lectures():
    s = summarize_usage([run(source="sample")])
    assert s["lectures"] == 0 and s["questions"] == 0 and s["sample_runs"] == 1 and s["median_seconds"] is None


def test_my_own_sessions_are_split_out():
    s = summarize_usage([run(session="me", owner=True), run(session="friend")])
    assert s["sessions"] == 2 and s["other_sessions"] == 1


def test_accuracy_and_ratings():
    events = [{"kind": "answer", "correct": c, "source": "pdf"} for c in (True, True, False, True)]
    events += [{"kind": "rating", "helpful": True, "source": "pdf"}]
    s = summarize_usage(events)
    assert s["accuracy"] == 0.75 and s["helpful"] == 1 and s["ratings"] == 1


def test_no_events():
    s = summarize_usage([])
    assert s["lectures"] == 0 and s["accuracy"] is None


def test_file_store_round_trip_and_daily_cap(tmp_path):
    m = Metrics(FileStore(tmp_path / "u.jsonl"))
    m.log("quiz", shared_key=True)
    m.log("quiz", shared_key=False)
    m.log("answer", correct=True)
    assert len(m.events()) == 3 and runs_last_day(m.events()) == 1
    assert runs_last_day([run(shared_key=True)]) == 0  # old


def test_broken_store_never_crashes_the_app():
    class Broken:
        def add(self, e):
            raise OSError

        def all(self):
            raise OSError

    m = Metrics(Broken())
    m.log("quiz")
    assert m.events() is None


def test_lecture_id_ignores_whitespace():
    assert lecture_id("a  b\n") == lecture_id("a b") != lecture_id("a c")
