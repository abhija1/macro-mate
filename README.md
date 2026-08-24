<div align="center">

# ⌨️ MacroMate

**speak the change · ship the macro**

[![Live App](https://img.shields.io/badge/live-macro--mate.streamlit.app-00C2E0?style=flat-square)](https://macro-mate.streamlit.app/)
[![Python](https://img.shields.io/badge/python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)]()
[![Streamlit](https://img.shields.io/badge/streamlit-1.44-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)]()
[![Gemini](https://img.shields.io/badge/gemini-multimodal-8E75B2?style=flat-square&logo=google&logoColor=white)]()

### [▶ Launch the live app](https://macro-mate.streamlit.app/)

</div>

---

```console
$ macromate --listen
[ok]   sheet loaded ......... sample_sales.csv (412 x 9)
[mic]  "remove the duplicate rows and clean up the status column"
[ai]   compiled 2 operations ............... risk: high
[sec]  AST gate ............................ passed
[run]  sandboxed exec ...................... -12 rows, 87 cells rewritten
[out]  macromate_pipeline.py + MacroMate.bas  ready
```

## The problem

Spreadsheet work gets *described* in plain English and then hand-translated into
formulas, filters, and VBA. The description is the real intent — the translation is
the tax. MacroMate removes the translation step, and unlike a chatbot, it hands back
an artifact you can run again next month.

## What it does

1. Upload a CSV or XLSX
2. **Speak** or type an instruction — *"drop the blank revenue rows, then filter to Q3"*
3. Gemini receives the audio **and** a live schema profile of your DataFrame in a
   single call, and returns structured JSON: transcript, pandas code, equivalent VBA,
   plain-English explanation, risk level
4. The code passes a static AST security gate before it is ever executed
5. It runs sandboxed on a deep copy — you see a before/after diff with KPI deltas
6. Approve it, and the change commits with full undo
7. Export the whole session as a **runnable `.py` pipeline** and an **importable
   `.bas` VBA module**

## Architecture

```mermaid
flowchart TD
    A[User] -->|CSV / XLSX| B[st.file_uploader]
    A -->|voice| C[st.audio_input]
    A -->|text| D[st.text_area]
    C --> E[st.form single submit]
    D --> E

    B --> F[(session_state: df, undo stack, macro log)]
    F --> G[schema.profile_dataframe]
    G --> H[prompts.build_context]

    E --> I[llm.generate_plan]
    H --> I
    I --> J{{Gemini multimodal}}
    J --> K[MacroPlan pydantic]

    K -->|clarification needed| A
    K -->|pandas_code| L[executor.validate_code<br/>AST security gate]
    L -->|blocked| M[UI error, nothing runs]
    L -->|clean| N[executor.run_transform<br/>sandboxed exec on deep copy]
    N --> O[executor.diff_report]
    O --> P[Before / After preview]
    P -->|approved| F
    P -->|discarded| A

    F --> Q[exporter]
    Q --> R[.py pipeline]
    Q --> S[.bas VBA module]
    Q --> T[cleaned .xlsx]
```

## Security model

An LLM writing code that a web app then `exec`s is a remote code execution vector.
MacroMate never trusts generated code:

| Layer | Mechanism |
|---|---|
| **Static analysis** | Every block is parsed to an AST and rejected for imports, `__dunder__` attributes, file/network I/O, `eval`/`exec`/`open`, and function definitions — *before* the interpreter sees it |
| **Restricted execution** | Runs against a whitelisted `__builtins__` map with only `df`, `pd`, and `np` in scope |
| **Isolation** | Executes on a deep copy; the committed frame is untouched until approval |
| **Result validation** | Rejects output that isn't a non-empty DataFrame |
| **Human approval** | The diff must be explicitly accepted; every step is undoable |

The dunder rule blocks the standard Python sandbox escape
(`__class__.__mro__[1].__subclasses__()`) without needing to enumerate exploits.

## Stack

| Layer | Tech |
|---|---|
| UI | Streamlit 1.44 (`session_state`, `form`, `audio_input`, `data_editor`, `metric`) |
| AI | Gemini via `google-genai` — multimodal audio, `system_instruction`, `response_schema` |
| Validation | Pydantic v2 — structured output, zero response parsing |
| Data | pandas · numpy · openpyxl |
| Safety | Python `ast` static analysis |

## Setup

```bash
git clone https://github.com/abhija1/macro-mate.git
cd macro-mate

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
```

Add your Gemini key (get one at [aistudio.google.com](https://aistudio.google.com/apikey)):

```toml
# .streamlit/secrets.toml
GEMINI_API_KEY = "your_key_here"
```

```bash
streamlit run app.py
```

Sample data lives at `assets/sample_sales.csv` — deliberately messy, with
case-variant duplicates, nulls, and repeated rows.

## Project layout

```
macro-mate/
├── app.py                  # UI layer only — no business logic
├── core/
│   ├── config.py           # constants, key resolution
│   ├── schema.py           # DataFrame profiling for prompt context
│   ├── prompts.py          # system instruction + dynamic context builder
│   ├── llm.py              # Gemini client, structured output, retry
│   ├── executor.py         # AST gate, sandbox, diff engine
│   ├── exporter.py         # .py / .bas / .xlsx generation
│   └── state.py            # session state, undo stack, macro log
├── assets/sample_sales.csv
├── docs/design_doc.md
└── requirements.txt
```

Every module in `core/` is a pure function set — testable without Streamlit running.

## Design notes

**Why send audio to Gemini instead of a speech-to-text library?** One API call
instead of two, and the model transcribes while already holding the column schema —
so a mumbled *"filter by ridjun"* resolves to the `region` column. Standalone STT
has no such context.

**Why `st.form`?** Streamlit reruns the script on every widget interaction. The form
batches text and audio into one submit event, so API calls map one-to-one to user
intents rather than to keystrokes.

**Why `response_schema` instead of parsing text?** Regex-parsing LLM prose is a bug
generator. The Pydantic schema makes malformed output structurally impossible — there
is no parsing code in this app.

## Roadmap

- Multi-sheet workbook support
- Saved macro library keyed by schema fingerprint, auto-suggesting on matching uploads
- Dry-run impact estimates for high-risk operations
- Named ranges and formula preservation in XLSX export

---

<div align="center">

Built by **Abhijai Dagar** · B.Tech, Delhi Technological University

MirAI School of Technology Capstone — Problem #16, Voice-Activated Excel Macro Builder

[Live app](https://macro-mate.streamlit.app/) · [LinkedIn](https://www.linkedin.com/in/abhijai-dagar-b11a25334) · [Project post](https://www.linkedin.com/posts/abhijai-dagar-b11a25334_streamlit-geminiai-python-activity-7497720289661775873-YAp5)

</div>