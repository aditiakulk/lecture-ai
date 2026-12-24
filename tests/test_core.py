import io
from types import SimpleNamespace as NS

import pytest
from reportlab.pdfgen import canvas

from lectureai.core import LectureAI, LectureError, Question, Quiz, extract_pdf, quiz_to_text, trim_lecture


def mc(**kw):
    base = dict(type="multiple_choice", question="Q?", options=["a", "b", "c", "d"], correct_index=1, answer="b")
    return Question(**{**base, "explanation": "because", **kw})


def short(**kw):
    base = dict(type="short_answer", question="Why?", options=[], correct_index=-1, answer="because", explanation="")
    return Question(**{**base, **kw})


# stands in for the anthropic client and remembers what it was asked
class FakeClient:
    def __init__(self, text="a summary", quiz=None):
        self.messages, self.text, self.quiz, self.calls = self, text, quiz, []

    def create(self, **kw):
        self.calls.append(kw)
        blocks = [NS(type="thinking", thinking="hmm"), NS(type="text", text=self.text)]
        return NS(content=blocks, usage=NS(input_tokens=10, output_tokens=5))

    def parse(self, **kw):
        self.calls.append(kw)
        return NS(parsed_output=self.quiz, usage=NS(input_tokens=10, output_tokens=5))


def make_pdf(*pages):
    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    for text in pages:
        c.drawString(72, 720, text)
        c.showPage()
    c.save()
    return buf.getvalue()


def test_pdf_text_and_page_count():
    text, pages = extract_pdf(make_pdf("forwarding", "hazards"))
    assert pages == 2 and "forwarding" in text and "hazards" in text


@pytest.mark.parametrize("data", [b"not a pdf", make_pdf("")])
def test_bad_or_scanned_pdf_gives_a_real_error(data):
    with pytest.raises(LectureError):
        extract_pdf(data)


def test_long_lecture_is_not_cut_at_6000_chars_anymore():
    text = "A sentence about caches. " * 2000
    assert trim_lecture(text).text == text.strip()


def test_trim_stops_at_a_sentence_and_says_so():
    lecture = trim_lecture("One sentence here. " * 100, limit=500)
    assert lecture.trimmed and len(lecture.text) <= 500 and lecture.text.endswith(".")


def test_summary_skips_non_text_blocks_and_sends_whole_lecture():
    client = FakeClient("the summary")
    result = LectureAI(client).summarize("x " * 20000, "Deep Dive")
    assert result.value == "the summary" and result.input_tokens == 10
    assert "x " * 20000 in client.calls[0]["messages"][0]["content"]


def test_empty_summary_is_an_error():
    with pytest.raises(LectureError):
        LectureAI(FakeClient("  ")).summarize("text", "Quick Overview")


BAD = [mc(correct_index=4), mc(correct_index=-1), mc(options=[]), mc(question=" "), short(answer="")]


@pytest.mark.parametrize("bad", BAD)
def test_broken_questions_get_dropped(bad):
    result = LectureAI(FakeClient(quiz=Quiz(questions=[bad, mc()]))).make_quiz("text", 5, "Mixed")
    assert result.value == [mc()]


@pytest.mark.parametrize("quiz", [None, Quiz(questions=[]), Quiz(questions=[mc(correct_index=9)])])
def test_quiz_with_nothing_usable_is_an_error(quiz):
    with pytest.raises(LectureError):
        LectureAI(FakeClient(quiz=quiz)).make_quiz("text", 5, "Mixed")


def test_never_returns_more_questions_than_asked():
    result = LectureAI(FakeClient(quiz=Quiz(questions=[mc()] * 9))).make_quiz("text", 5, "Mixed")
    assert len(result.value) == 5


def test_missed_questions_go_into_the_next_prompt():
    client = FakeClient(quiz=Quiz(questions=[mc()]))
    LectureAI(client).make_quiz("text", 3, "Mixed", missed=["What is a load-use hazard?"])
    assert "What is a load-use hazard?" in client.calls[0]["messages"][0]["content"]


def test_export():
    out = quiz_to_text([mc(), short()])
    assert "B) b" in out and "Answer: b" in out and "Q2: Why?" in out
