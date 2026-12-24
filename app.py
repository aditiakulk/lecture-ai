import os
import uuid

import anthropic
import streamlit as st

from lectureai.core import (
    DEFAULT_MODEL,
    DEPTHS,
    QUIZ_TYPES,
    LectureAI,
    LectureError,
    extract_pdf,
    quiz_to_text,
    trim_lecture,
)
from lectureai.metrics import FileStore, Metrics, MongoStore, lecture_id, runs_last_day, summarize_usage

REPO = "https://github.com/aditiakulk/lecture-ai"

st.set_page_config(page_title="LectureAI", page_icon="🎓", layout="centered")


# --- setup ---
# streamlit secrets when it's deployed, env vars when it's local
def setting(name: str, default: str = "") -> str:
    try:
        return str(st.secrets[name])
    except (KeyError, FileNotFoundError):
        return os.environ.get(name, default)


@st.cache_resource
def get_metrics() -> Metrics:
    uri = setting("MONGODB_URI")
    return Metrics(MongoStore(uri) if uri else FileStore())


SHARED_KEY = setting("ANTHROPIC_API_KEY")
MODEL = setting("LECTUREAI_MODEL", DEFAULT_MODEL)
# the demo runs on my key, so cap it per visitor and per day
SESSION_LIMIT = int(setting("SESSION_LIMIT", "8"))
DAILY_LIMIT = int(setting("DAILY_LIMIT", "150"))

metrics = get_metrics()
state = st.session_state
state.setdefault("session", uuid.uuid4().hex[:12])
state.setdefault("runs", 0)
state.setdefault("summary", None)
state.setdefault("quiz", None)
state.setdefault("quiz_round", 0)
state.setdefault("answers", {})
state.setdefault("logged", set())

# i open the app with ?owner=1 so my own runs get counted separately
OWNER = st.query_params.get("owner") == "1"


def track(kind: str, **data):
    metrics.log(kind, session=state.session, owner=OWNER, **data)


# --- running the model ---
# checks limits, calls the API, logs the run. returns None if anything went wrong
def run(kind: str, lecture, source: str, call):
    if not state.get("own_key"):
        if not SHARED_KEY:
            st.error("There's no API key set up. Add your own in the sidebar.")
            return None
        if state.runs >= SESSION_LIMIT:
            st.warning("That's the free limit for one visit. Add your own API key in the sidebar to keep going.")
            return None
        events = metrics.events()
        if events is not None and runs_last_day(events) >= DAILY_LIMIT:
            st.warning("The demo hit its limit for today. Add your own API key in the sidebar, or come back tomorrow.")
            return None

    try:
        with st.spinner("Reading the lecture..."):
            client = anthropic.Anthropic(api_key=state.get("own_key") or SHARED_KEY)
            result = call(LectureAI(client, MODEL))
    except LectureError as e:
        st.error(str(e))
        return None
    except anthropic.AuthenticationError:
        st.error("That API key didn't work.")
        return None
    except anthropic.RateLimitError:
        st.error("Too many requests right now. Wait a minute and try again.")
        return None
    except (anthropic.APIError, ValueError):
        st.error("The request failed. Try again in a bit.")
        return None

    state.runs += 1
    track(
        kind,
        lecture=lecture_id(lecture.text),
        source=source,
        pages=lecture.pages,
        words=lecture.words,
        seconds=round(result.seconds, 2),
        input_tokens=result.input_tokens,
        output_tokens=result.output_tokens,
        shared_key=not state.get("own_key"),
        questions=len(result.value) if kind == "quiz" else 0,
    )
    return result


def new_quiz(lecture, source, count, kind, missed=None):
    result = run("quiz", lecture, source, lambda ai: ai.make_quiz(lecture.text, count, kind, missed))
    if result:
        state.quiz = {
            "questions": result.value,
            "seconds": result.seconds,
            "lecture": lecture,
            "source": source,
            "kind": kind,
        }
        # new round = new widget keys, otherwise old answers stick to the new questions
        state.quiz_round += 1


@st.cache_data(show_spinner=False)
def read_pdf(data: bytes):
    return extract_pdf(data)


@st.cache_data
def sample_text() -> str:
    with open("demo/sample_lecture.md") as f:
        return f.read()


# --- quiz ---
def show_quiz():
    quiz = state.quiz
    questions = quiz["questions"]
    st.subheader(f"Quiz ({len(questions)} questions)")
    st.caption(f"Made in {quiz['seconds']:.1f}s")

    results = {}
    for i, q in enumerate(questions):
        key = f"{state.quiz_round}-{i}"
        with st.container(border=True):
            st.markdown(f"**{i + 1}. {q.question}**")
            if q.type == "multiple_choice":
                # first answer is final so the score means something. can't just disable the
                # radio for this, streamlit resets its value to None when it's disabled
                pick = state.answers.get(key)
                if pick is None:
                    pick = st.radio(
                        "Your answer",
                        range(len(q.options)),
                        format_func=lambda j, q=q: q.options[j],
                        index=None,
                        key=f"pick-{key}",
                        label_visibility="collapsed",
                    )
                    if pick is None:
                        continue
                    state.answers[key] = pick
                    st.rerun()
                for j, option in enumerate(q.options):
                    mark = "✅" if j == q.correct_index else "❌" if j == pick else "▫️"
                    st.markdown(f"{mark} {option}")
                results[i] = pick == q.correct_index
                if results[i]:
                    st.success(f"Correct. {q.explanation}")
                else:
                    st.error(f"Not quite, it's **{q.options[q.correct_index]}**. {q.explanation}")
            else:
                st.text_area("Your answer", key=f"text-{key}", height=80, label_visibility="collapsed")
                if not st.toggle("Show answer", key=f"show-{key}"):
                    continue
                st.info(f"{q.answer}\n\n{q.explanation}")
                grade = st.segmented_control("Did you get it?", ["Got it", "Missed it"], key=f"grade-{key}")
                if grade is None:
                    continue
                results[i] = grade == "Got it"

            # streamlit reruns the whole script on every click, so only log each answer once
            if key not in state.logged:
                state.logged.add(key)
                track("answer", source=quiz["source"], correct=results[i], type=q.type)

    done = len(results)
    st.progress(done / len(questions), text=f"{sum(results.values())} right out of {done} answered")
    left, right = st.columns(2)
    left.download_button("Download quiz", quiz_to_text(questions), "quiz.txt", width="stretch")

    missed = [questions[i].question for i, ok in results.items() if not ok]
    if done < len(questions) or not missed:
        return
    if right.button("Quiz me on what I missed", type="primary", width="stretch"):
        new_quiz(quiz["lecture"], quiz["source"], max(3, len(missed)), quiz["kind"], missed)
        st.rerun()


# --- page ---
with st.sidebar:
    st.header("Options")
    depth = st.selectbox("Summary depth", list(DEPTHS), index=1)
    quiz_type = st.selectbox("Question type", list(QUIZ_TYPES))
    count = st.slider("Number of questions", 3, 15, 5)
    st.divider()
    st.text_input(
        "Your Anthropic API key (optional)",
        type="password",
        key="own_key",
        help="Only needed if you hit the demo limit. It's used for your requests and never saved.",
    )
    st.caption(f"Built by Aditi Kulkarni · [Code on GitHub]({REPO})")

st.title("🎓 LectureAI")
st.write("Drop in a lecture and get a summary and a quiz you can actually take.")

study_tab, stats_tab = st.tabs(["Study", "Usage stats"])

with study_tab:
    choice = st.segmented_control(
        "Lecture", ["Try a sample", "Upload a PDF", "Paste text"], default="Try a sample", label_visibility="collapsed"
    )
    text, pages, source = "", 0, ""
    if choice == "Try a sample":
        text, source = sample_text(), "sample"
        with st.expander("Sample lecture: Pipelining and Hazards"):
            st.markdown(text.split("\n", 1)[1])
    elif choice == "Upload a PDF":
        upload = st.file_uploader("Lecture PDF", type="pdf")
        if upload:
            try:
                text, pages = read_pdf(upload.getvalue())
                source = "pdf"
            except LectureError as e:
                st.error(str(e))
    elif choice == "Paste text":
        text, source = st.text_area("Lecture notes or transcript", height=200), "text"

    st.caption("Your lecture goes to the Claude API to make the summary and quiz. LectureAI doesn't save the text.")

    if text.strip():
        lecture = trim_lecture(text, pages)
        page_info = f"{pages} pages, " if pages else ""
        st.caption(f"{page_info}{lecture.words:,} words")
        if lecture.trimmed:
            st.warning("This one's really long, so only the first part gets used.")

        a, b = st.columns(2)
        if a.button("Summarize", type="primary", width="stretch"):
            result = run("summary", lecture, source, lambda ai: ai.summarize(lecture.text, depth))
            if result:
                state.summary = {"text": result.value, "seconds": result.seconds, "source": source}
        if b.button("Quiz me", type="primary", width="stretch"):
            new_quiz(lecture, source, count, quiz_type)

    # these live in session state so clicking something doesn't make them disappear
    if state.summary:
        st.subheader("Summary")
        st.caption(f"Made in {state.summary['seconds']:.1f}s")
        with st.container(border=True):
            st.markdown(state.summary["text"])
        st.download_button("Download summary", state.summary["text"], "summary.md")

    if state.quiz:
        show_quiz()

    if state.summary or state.quiz:
        st.write("Was this useful?")
        rating = st.feedback("thumbs", key="rating")
        if rating is not None and "rating" not in state.logged:
            state.logged.add("rating")
            track("rating", helpful=bool(rating), source=(state.quiz or state.summary)["source"])

with stats_tab:
    events = metrics.events()
    if events is None:
        st.warning("Can't load the stats right now.")
    else:
        s = summarize_usage(events)
        cells = [
            ("Lectures processed", s["lectures"]),
            ("Pages read", s["pages"]),
            ("Quiz questions written", s["questions"]),
            ("Questions answered", s["answers"]),
            ("Answered correctly", "–" if s["accuracy"] is None else f"{s['accuracy']:.0%}"),
            ("Median time per run", "–" if s["median_seconds"] is None else f"{s['median_seconds']:.1f}s"),
            ("Study sessions", s["sessions"]),
            ("Sessions that weren't me", s["other_sessions"]),
            ("Rated useful", "–" if s["helpful"] is None else f"{s['helpful']:.0%} of {s['ratings']}"),
        ]
        for row in range(0, len(cells), 3):
            for col, (label, value) in zip(st.columns(3), cells[row : row + 3], strict=True):
                col.metric(label, value)
        st.caption(
            f"Counts real lectures only. The built-in sample ({s['sample_runs']} runs) isn't included. "
            "A session is one visit, so the same person can show up more than once."
        )
