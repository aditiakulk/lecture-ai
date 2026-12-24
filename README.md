# LectureAI

Upload a lecture PDF (or paste notes) and get a summary plus a quiz you can
actually take. It grades you as you go, then writes a new quiz on whatever you
got wrong.

Built with Python, Streamlit, and the Claude API.

## what it does

- summaries at 3 depths, from a few sentences to a full study guide
- multiple choice, short answer, or mixed quizzes, graded as you answer
- "quiz me on what I missed" makes a new round from your wrong answers
- built-in sample lecture, so you can try it without uploading anything
- a stats tab with real usage: lectures, questions answered, median time per run

## running it

```
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key
streamlit run app.py
```

Tests don't need a key:

```
pip install -r requirements-dev.txt
pytest
```

## settings

Set these as environment variables, or in the app's secrets on Streamlit Cloud.

| name | what it's for |
|---|---|
| `ANTHROPIC_API_KEY` | key the demo runs on |
| `MONGODB_URI` | where usage stats get saved. without it they go to a local file |
| `LECTUREAI_MODEL` | which Claude model to use, defaults to `claude-haiku-5-5` |
| `SESSION_LIMIT` | runs per visit on my key, default 8 |
| `DAILY_LIMIT` | runs per day on my key, default 150 |

## how it works

`app.py` is just the UI. The PDF parsing, prompts, and quiz checking are in
`lectureai/core.py`, and usage tracking is in `lectureai/metrics.py`.

Quizzes use structured output, so the API returns JSON that matches a pydantic
model. That only checks the shape though, so every question also gets checked
for things like whether the correct answer index actually exists.

## bugs i fixed along the way

- **the quiz disappeared when you clicked anything.** Streamlit reruns the whole
  script on every click, so the quiz has to live in session state.
- **long lectures got cut to about 2 pages with no warning.** Input was sliced
  at 6,000 characters. Now it's 150,000 and the app tells you if it trims.
- **quiz parsing only worked by luck.** `lstrip("```json")` strips a set of
  characters, not a prefix. Structured output replaced it.

## privacy

Lecture text goes to the Claude API and isn't saved by the app. The usage log
only has counts, timings, and a hash of the text so the same lecture isn't
counted twice.

## limits

- scanned PDFs don't work since there's no text to read
- a session is one visit, so the same person can count more than once
