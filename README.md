# LectureAI – GT Study Tools

An AI-powered tool that transforms lecture PDFs and transcripts into structured summaries and auto-generated quizzes. Built with the Anthropic Claude API and Streamlit.

## What it does

- **Upload a lecture PDF or paste transcript text**
- **Generate a structured summary** at three depth levels (Quick Overview, Standard Summary, Deep Dive)
- **Auto-generate quiz questions** — multiple choice, short answer, or mixed — with answer keys and explanations
- **Export** summaries and quizzes as downloadable text files

## Built for

Georgia Tech instructors and students who want to quickly synthesize lecture content and generate study materials — directly aligned with the GT AI Makerspace Nexus VIP's mission of building AI tools for GT teaching.

## Stack

- **Frontend:** Streamlit
- **AI:** Anthropic Claude API (`claude-sonnet-4-6`)
- **PDF parsing:** pdfplumber

## Setup

```bash
pip install -r requirements.txt
streamlit run app.py
```

Add your Anthropic API key in the sidebar when the app loads.

## Project Structure

```
lecture-summarizer/
├── app.py            # Main Streamlit app
├── requirements.txt  # Dependencies
└── README.md
```

## Author

Aditi Kulkarni · Georgia Tech Computer Engineering · Class of 2028  
[aditiakulkarni.netlify.app](https://aditikulkarni.netlify.app) · [github.com/aditiakulk](https://github.com/aditiakulk)
