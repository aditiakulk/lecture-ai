# runs the real app headless, with the API call swapped for a fake one

import json
from types import SimpleNamespace as NS

import pytest
from streamlit.testing.v1 import AppTest

import lectureai.core as core

QUESTIONS = [
    core.Question(type="multiple_choice", question=f"Question {i}?", options=["w", "x", "y", "z"], correct_index=1,
                  answer="x", explanation="why") for i in range(2)
]


@pytest.fixture
def app(monkeypatch, tmp_path):
    import streamlit as st

    st.cache_resource.clear()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("SESSION_LIMIT", "2")
    monkeypatch.delenv("MONGODB_URI", raising=False)
    log = tmp_path / "usage.jsonl"
    monkeypatch.setattr("lectureai.metrics.FileStore.__init__", lambda self, path=None: setattr(self, "path", log))
    missed = []

    def fake_quiz(self, lecture, count, kind, wrong=None):
        missed.append(wrong)
        return core.Result(QUESTIONS, 1.0, 1, 1)

    monkeypatch.setattr(core.LectureAI, "make_quiz", fake_quiz)
    monkeypatch.setattr(core.LectureAI, "summarize", lambda self, text, depth: core.Result("the summary", 1.0, 1, 1))
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    assert not at.exception
    return NS(at=at, log=log, missed=missed)


def click(at, label):
    next(b for b in at.button if b.label == label).click()
    at.run()
    assert not at.exception


def events(app):
    return [json.loads(x) for x in app.log.read_text().splitlines()]


def test_quiz_stays_after_answering_and_retry_uses_missed(app):
    click(app.at, "Quiz me")
    app.at.radio[0].set_value(1).run()
    assert len(app.at.success) == 1  # quiz used to vanish on the next click
    app.at.radio[0].set_value(0).run()
    assert len(app.at.radio) == 0  # both locked now
    assert len(app.at.success) == 1 and len(app.at.error) == 1
    assert [e["correct"] for e in events(app) if e["kind"] == "answer"] == [True, False]

    click(app.at, "Quiz me on what I missed")
    assert app.missed[-1] == ["Question 1?"]
    assert len(app.at.radio) == 2 and all(r.value is None for r in app.at.radio)


def test_summary_survives_making_a_quiz(app):
    click(app.at, "Summarize")
    click(app.at, "Quiz me")
    assert any("the summary" in m.value for m in app.at.markdown)


def test_session_limit(app):
    for _ in range(3):
        click(app.at, "Summarize")
    assert sum(e["kind"] == "summary" for e in events(app)) == 2
    assert "free limit" in app.at.warning[0].value


def test_nothing_private_is_logged(app):
    click(app.at, "Quiz me")
    assert "pipeline" not in app.log.read_text().lower()
