# PyBot — Intelligent Terminal Chatbot

A smart, conversational chatbot that runs entirely in your terminal.
Ask it anything — it searches the web in real time and understands context across the conversation.

---

## Features

- **Ask anything in plain English** — no keywords or special syntax needed
- **Context-aware** — remembers the last 8 exchanges and resolves follow-up questions like "tell me more" or "who is he?"
- **Intent detection** — understands whether you want a definition, biography, comparison, list, or explanation, and formats the answer accordingly
- **Compare topics** — "Python vs JavaScript" or "difference between DNA and RNA" gives a side-by-side answer
- **Math & Calculus** — evaluates arithmetic, algebra, integrals, and derivatives locally without any internet connection
- **Conversation history** — every session is automatically saved to `chat_history.txt` with timestamps

---

## Requirements

- Python 3.10 or higher
- Internet connection (for knowledge lookups)
- No external packages required — uses Python's built-in libraries only

**Optional** (improves SSL reliability on macOS):
```bash
pip install certifi
```

---

## Getting Started

### 1. Run the chatbot

```bash
python chatbot.py
```

That's it. No setup, no configuration, no API keys.

### 2. Fix SSL on macOS (if you see a certificate error on first run)

Run this once in your terminal, then restart the chatbot:

```bash
/Applications/Python\ 3.x/Install\ Certificates.command
```

Or:
```bash
pip install certifi
```

---

## Usage

Just type your question naturally and press Enter.

```
You   : What is machine learning?
PyBot : Machine learning is a branch of artificial intelligence that enables
        systems to learn and improve from experience without being explicitly
        programmed...

You   : Give me an example
PyBot : Here's more on machine learning:
        A common example is email spam filters, which learn from thousands
        of labelled emails to identify patterns...

You   : Compare supervised vs unsupervised learning
PyBot : ◆ Supervised Learning
        Supervised learning uses labelled training data...

        ◆ Unsupervised Learning
        Unsupervised learning finds patterns in data without labels...
```

---

## Built-in Commands

| Command  | What it does                                  |
|----------|-----------------------------------------------|
| `help`   | Show the help screen with example questions   |
| `memory` | Show the current conversation topic and turns |
| `clear`  | Wipe conversation memory and start fresh      |
| `bye`    | Exit  (also: `exit`, `quit`)                  |

---

## Example Questions

**General Knowledge**
- What is quantum mechanics?
- Who was Nikola Tesla?
- Where is the Sahara Desert?
- When did World War II end?
- Explain how a jet engine works

**Comparisons**
- Python vs JavaScript
- Difference between mitosis and meiosis
- Nuclear fission vs nuclear fusion

**Lists**
- List types of cloud formations
- What are the types of machine learning?
- Name the planets in the solar system

**Follow-ups**
- Tell me more
- What else?
- Give me an example
- Tell me more about him / her / it

**India & Engineering**
- Who was Chhatrapati Shivaji?
- What is vehicle dynamics?
- Explain FEA analysis
- What is the Chandrayaan mission?

**Math & Calculus**
- What is sqrt(256) + 3^4?
- Integral of x^2 + 3x + 1
- Derivative of sin(x)
- Calculate 15% of 840

---

## How It Works

```
Your question
      ↓
Local engine          → math, calculus, date/time, greetings (instant, no internet)
      ↓
Context resolution    → "it / he / she / tell me more" resolved from conversation
      ↓
Intent detection      → define / explain / compare / list / who / where / when / more
      ↓
Search pipeline
   1. DuckDuckGo Instant Answers   fast direct facts
   2. Wikipedia direct lookup      article summary
   3. Wikipedia full-text search   broader topic match
   4. Wikipedia with query variants last resort attempt
      ↓
Answer formatted by intent (length and structure adjusted automatically)
      ↓
Saved to chat_history.txt
```

---

## Project Files

```
chatbot_project/
│
├── chatbot.py          ← Main file — run this
├── chat_history.txt    ← Auto-created, logs every session with timestamps
├── requirements.txt    ← Dependency notes (no installs needed)
└── README.md           ← This file
```

---

## Customisation

Open `chatbot.py` and edit the constants at the top of the file:

```python
BOT_NAME     = "PyBot"          # Change the bot's display name
HISTORY_FILE = "chat_history.txt"  # Change the log file name
MEMORY_TURNS = 8                # How many exchanges the bot remembers
```

---

## Chat History Format

Every conversation is logged automatically:

```
============================================================
  SESSION — 2026-05-20 09:15:42
============================================================
[2026-05-20 09:15:43] You   : Who was APJ Abdul Kalam?
[2026-05-20 09:15:44] PyBot : APJ Abdul Kalam was an Indian aerospace scientist
                              who served as the 11th President of India...
------------------------------------------------------------
```

---

*Built with Python*
