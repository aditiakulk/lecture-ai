import streamlit as st
import anthropic
import pdfplumber
import json
import io

# ── Page config ────────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="LectureAI – GT Study Tools",
    page_icon="🎓",
    layout="wide",
)

# ── Custom CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=DM+Mono:wght@400;500&display=swap');

  html, body, [class*="css"] { font-family: 'Inter', sans-serif; }

  .main { background: #0f1117; }

  .hero {
    background: linear-gradient(135deg, #1a1f2e 0%, #0f1117 100%);
    border: 1px solid #2a2f3e;
    border-radius: 16px;
    padding: 2.5rem 2rem 2rem 2rem;
    margin-bottom: 2rem;
  }
  .hero h1 {
    font-size: 2.4rem;
    font-weight: 700;
    color: #f0f4ff;
    margin: 0 0 0.4rem 0;
    letter-spacing: -0.02em;
  }
  .hero p {
    color: #8892a4;
    font-size: 1rem;
    margin: 0;
  }
  .hero .badge {
    display: inline-block;
    background: #1e3a5f;
    color: #60a5fa;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    padding: 0.25rem 0.65rem;
    border-radius: 20px;
    margin-bottom: 1rem;
  }

  .card {
    background: #1a1f2e;
    border: 1px solid #2a2f3e;
    border-radius: 12px;
    padding: 1.5rem;
    margin-bottom: 1rem;
  }
  .card h3 {
    color: #f0f4ff;
    font-size: 1rem;
    font-weight: 600;
    margin: 0 0 0.75rem 0;
  }

  .summary-text {
    background: #0f1117;
    border-left: 3px solid #3b82f6;
    border-radius: 0 8px 8px 0;
    padding: 1rem 1.25rem;
    color: #c8d0e0;
    font-size: 0.92rem;
    line-height: 1.7;
    white-space: pre-wrap;
  }

  .quiz-question {
    background: #0f1117;
    border: 1px solid #2a2f3e;
    border-radius: 10px;
    padding: 1.1rem 1.25rem;
    margin-bottom: 0.85rem;
  }
  .quiz-question .q-num {
    font-family: 'DM Mono', monospace;
    font-size: 0.72rem;
    color: #3b82f6;
    font-weight: 500;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 0.35rem;
  }
  .quiz-question .q-text {
    color: #f0f4ff;
    font-size: 0.95rem;
    font-weight: 500;
    margin-bottom: 0.6rem;
  }
  .quiz-question .q-answer {
    color: #4ade80;
    font-size: 0.85rem;
    font-family: 'DM Mono', monospace;
  }
  .quiz-question .q-answer.hidden {
    filter: blur(4px);
    cursor: pointer;
    user-select: none;
  }

  .stButton > button {
    background: #3b82f6;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 0.6rem 1.5rem;
    font-weight: 600;
    font-size: 0.92rem;
    transition: background 0.2s;
    width: 100%;
  }
  .stButton > button:hover { background: #2563eb; border: none; }

  .stTextArea textarea {
    background: #0f1117 !important;
    border: 1px solid #2a2f3e !important;
    border-radius: 8px !important;
    color: #c8d0e0 !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.9rem !important;
  }

  .stSelectbox > div > div {
    background: #1a1f2e !important;
    border: 1px solid #2a2f3e !important;
    color: #c8d0e0 !important;
  }

  .stFileUploader {
    background: #1a1f2e;
    border: 1px dashed #2a2f3e;
    border-radius: 10px;
    padding: 0.5rem;
  }

  .metric-row {
    display: flex;
    gap: 1rem;
    margin-bottom: 1.5rem;
  }
  .metric-box {
    flex: 1;
    background: #1a1f2e;
    border: 1px solid #2a2f3e;
    border-radius: 10px;
    padding: 1rem;
    text-align: center;
  }
  .metric-box .val {
    font-size: 1.6rem;
    font-weight: 700;
    color: #3b82f6;
    font-family: 'DM Mono', monospace;
  }
  .metric-box .lbl {
    font-size: 0.75rem;
    color: #8892a4;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    margin-top: 0.2rem;
  }

  div[data-testid="stMarkdownContainer"] p { color: #c8d0e0; }
  label { color: #8892a4 !important; font-size: 0.85rem !important; }
  h2, h3 { color: #f0f4ff !important; }
</style>
""", unsafe_allow_html=True)


# ── Helpers ────────────────────────────────────────────────────────────────────
def extract_text_from_pdf(uploaded_file) -> str:
    text = []
    with pdfplumber.open(io.BytesIO(uploaded_file.read())) as pdf:
        for page in pdf.pages:
            t = page.extract_text()
            if t:
                text.append(t)
    return "\n\n".join(text)


def call_claude(system_prompt: str, user_prompt: str, api_key: str) -> str:
    client = anthropic.Anthropic(api_key=api_key)
    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2000,
        system=system_prompt,
        messages=[{"role": "user", "content": user_prompt}],
    )
    return message.content[0].text


def generate_summary(text: str, depth: str, api_key: str) -> str:
    depth_instructions = {
        "Quick Overview": "Write a concise 3-5 sentence summary capturing only the most essential ideas.",
        "Standard Summary": "Write a clear, structured summary in 2-3 paragraphs covering main concepts, key arguments, and important details.",
        "Deep Dive": "Write a comprehensive summary with clear sections for: Main Topics, Key Concepts & Definitions, Important Details, and Takeaways.",
    }
    system = """You are an expert academic summarizer helping Georgia Tech instructors and students.
Your summaries are clear, accurate, and pedagogically useful."""

    user = f"""Summarize this lecture content:

{text[:6000]}

Instructions: {depth_instructions[depth]}

Write in plain prose. No bullet spam. Make it genuinely useful for a student studying for an exam."""
    return call_claude(system, user, api_key)


def generate_quiz(text: str, num_q: int, q_type: str, api_key: str) -> list[dict]:
    type_instructions = {
        "Multiple Choice": "Generate multiple choice questions with 4 options (A, B, C, D). Mark the correct answer.",
        "Short Answer": "Generate short answer questions that require a 1-3 sentence response.",
        "Mixed": "Generate a mix of multiple choice and short answer questions.",
    }
    system = """You are an expert educator creating quiz questions for Georgia Tech courses.
Questions should test real understanding, not just memorization.
Respond ONLY with valid JSON — no preamble, no markdown fences."""

    user = f"""Based on this lecture content, generate {num_q} quiz questions.

Content:
{text[:6000]}

Type: {type_instructions[q_type]}

Return a JSON array like this:
[
  {{
    "question": "What is...",
    "type": "multiple_choice",
    "options": ["A) ...", "B) ...", "C) ...", "D) ..."],
    "answer": "B) ...",
    "explanation": "Brief explanation of why this is correct."
  }},
  {{
    "question": "Explain...",
    "type": "short_answer",
    "options": [],
    "answer": "The answer is...",
    "explanation": ""
  }}
]"""

    raw = call_claude(system, user, api_key)
    # strip any accidental markdown fences
    raw = raw.strip().lstrip("```json").lstrip("```").rstrip("```").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return []


# ── UI ─────────────────────────────────────────────────────────────────────────
st.markdown("""
<div class="hero">
  <div class="badge">Georgia Tech · AI Teaching Tools</div>
  <h1>LectureAI</h1>
  <p>Drop in a lecture — get an instant summary and a ready-to-use quiz. Built for GT instructors and students.</p>
</div>
""", unsafe_allow_html=True)

# Sidebar
with st.sidebar:
    st.markdown("### ⚙️ Settings")
    api_key = st.text_input("Anthropic API Key", type="password", placeholder="sk-ant-...")
    st.markdown("---")
    st.markdown("### 📄 Summary Options")
    summary_depth = st.selectbox("Depth", ["Quick Overview", "Standard Summary", "Deep Dive"])
    st.markdown("### 📝 Quiz Options")
    num_questions = st.slider("Number of Questions", 3, 15, 5)
    question_type = st.selectbox("Question Type", ["Multiple Choice", "Short Answer", "Mixed"])
    st.markdown("---")
    st.markdown("<span style='color:#8892a4;font-size:0.8rem'>Built with Claude · Aditi Kulkarni</span>", unsafe_allow_html=True)

# Input
st.markdown("### 📥 Input")
input_tab1, input_tab2 = st.tabs(["Upload PDF", "Paste Text"])

lecture_text = ""
with input_tab1:
    uploaded = st.file_uploader("Upload a lecture PDF or transcript", type=["pdf"])
    if uploaded:
        with st.spinner("Reading PDF..."):
            lecture_text = extract_text_from_pdf(uploaded)
        st.success(f"Extracted {len(lecture_text):,} characters from {uploaded.name}")

with input_tab2:
    pasted = st.text_area("Paste lecture transcript or notes here", height=200,
                          placeholder="Paste your lecture notes, slides text, or transcript...")
    if pasted:
        lecture_text = pasted

# Generate
if lecture_text:
    words = len(lecture_text.split())
    chars = len(lecture_text)
    st.markdown(f"""
    <div class="metric-row">
      <div class="metric-box"><div class="val">{words:,}</div><div class="lbl">Words</div></div>
      <div class="metric-box"><div class="val">{chars:,}</div><div class="lbl">Characters</div></div>
      <div class="metric-box"><div class="val">~{words//200} min</div><div class="lbl">Read time</div></div>
    </div>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    run_summary = col1.button("✨ Generate Summary")
    run_quiz = col2.button("🧠 Generate Quiz")

    if not api_key and (run_summary or run_quiz):
        st.error("Add your Anthropic API key in the sidebar to continue.")

    # Summary
    if run_summary and api_key:
        with st.spinner("Summarizing lecture..."):
            summary = generate_summary(lecture_text, summary_depth, api_key)
        st.markdown("---")
        st.markdown("### 📋 Summary")
        st.markdown(f'<div class="card"><div class="summary-text">{summary}</div></div>', unsafe_allow_html=True)
        st.download_button("⬇ Download Summary", summary, file_name="lecture_summary.txt")

    # Quiz
    if run_quiz and api_key:
        with st.spinner("Generating quiz questions..."):
            questions = generate_quiz(lecture_text, num_questions, question_type, api_key)

        if questions:
            st.markdown("---")
            st.markdown(f"### 📝 Quiz · {len(questions)} Questions")
            show_answers = st.toggle("Show Answers", value=False)

            for i, q in enumerate(questions):
                opts_html = ""
                if q.get("options"):
                    opts_html = "<div style='margin:0.5rem 0;'>" + "".join(
                        f"<div style='color:#8892a4;font-size:0.87rem;padding:0.15rem 0'>{o}</div>"
                        for o in q["options"]
                    ) + "</div>"

                answer_html = f'<div class="q-answer">✓ {q["answer"]}</div>' if show_answers else \
                              f'<div class="q-answer" style="color:#8892a4;font-style:italic">Answer hidden — toggle above to reveal</div>'

                exp_html = f'<div style="color:#8892a4;font-size:0.82rem;margin-top:0.4rem">{q.get("explanation","")}</div>' \
                           if show_answers and q.get("explanation") else ""

                st.markdown(f"""
                <div class="quiz-question">
                  <div class="q-num">Question {i+1} · {q.get("type","").replace("_"," ").title()}</div>
                  <div class="q-text">{q["question"]}</div>
                  {opts_html}
                  {answer_html}
                  {exp_html}
                </div>
                """, unsafe_allow_html=True)

            # Export quiz as text
            quiz_export = "\n\n".join(
                f"Q{i+1}: {q['question']}\n" +
                ("\n".join(q.get("options", [])) + "\n" if q.get("options") else "") +
                f"Answer: {q['answer']}\n" +
                (f"Explanation: {q['explanation']}" if q.get("explanation") else "")
                for i, q in enumerate(questions)
            )
            st.download_button("⬇ Download Quiz", quiz_export, file_name="quiz.txt")
        else:
            st.error("Couldn't parse quiz response. Try again.")

else:
    st.markdown("""
    <div class="card" style="text-align:center;padding:3rem;">
      <div style="font-size:2.5rem;margin-bottom:1rem">🎓</div>
      <div style="color:#8892a4">Upload a PDF or paste lecture text above to get started.</div>
    </div>
    """, unsafe_allow_html=True)
