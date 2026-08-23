# MacroMate — Technical Design Document

**Author:** Abhijai Dagar · B.Tech, Delhi Technological University
**Capstone:** MirAI School of Technology — Problem #16, Voice-Activated Excel Macro Builder
**Live:** https://macro-mate.streamlit.app/
**Repository:** https://github.com/abhija1/macro-mate

---

## 1. Problem framing

The original brief asks for a tool where a tax professional speaks a spreadsheet
action and receives the corresponding pandas or VBA code.

Code generation alone leaves the user holding a snippet they still have to trust,
paste, and run somewhere else. MacroMate extends the brief in three directions:

1. **Execution** — the generated code runs, safely, inside the app
2. **Verification** — the user sees a before/after diff before anything commits
3. **Persistence** — the session compiles into a reusable `.py` and `.bas` artifact

The last point is the design thesis. A chatbot's output dies with the session; a
macro builder's output is a file you run again next quarter.

---

## 2. Module responsibilities

| Module | Responsibility | Streamlit dependency |
|---|---|---|
| `app.py` | UI composition and event handling only | Yes |
| `core/config.py` | Constants, model list, API key resolution | Minimal |
| `core/schema.py` | DataFrame profiling and health metrics | No |
| `core/prompts.py` | System instruction, dynamic context assembly | No |
| `core/llm.py` | Gemini client, structured output, retry policy | Cache only |
| `core/executor.py` | AST validation, sandboxed execution, diff engine | No |
| `core/exporter.py` | Artifact generation (`.py`, `.bas`, `.xlsx`) | No |
| `core/state.py` | Session state, undo stack, macro log | Yes |

Business logic lives in pure functions, so every transformation and security check is
testable without a Streamlit server running. `app.py` holds no logic beyond layout
and dispatch.

---

## 3. Data flow

```
upload → profile → context → Gemini → validate → sandbox → diff → approve → commit
                      ↑                                                        │
                      └────────────── macro log feeds next context ────────────┘
```

**Upload.** `st.file_uploader` reads CSV or XLSX into `session_state.df`, with an
untouched copy in `df_original` for full reset.

**Profile.** `profile_dataframe` emits a compact JSON description: exact column
names, dtypes, null counts, cardinality, and either min/max (numeric, datetime) or
up to five sample values (text). Token-cheap by design — the model needs the shape
of the data, not the data.

**Context.** `build_context` assembles an f-string containing the instruction source,
the typed command, the live schema, and the last six applied operations. Regenerated
on every call, so the model always sees the *current* frame rather than the uploaded
one — this is what prevents references to columns dropped in a previous step.

**Generate.** A single `generate_content` call carries the system instruction, the
context, and (when present) raw WAV bytes. `response_schema` binds the reply to a
Pydantic model.

**Validate → sandbox → diff.** See §5.

**Approve.** `state.commit` pushes the prior frame onto the undo stack, swaps in the
new one, and appends the step to the macro log.

---

## 4. AI integration strategy

**Single-call multimodality.** Audio and schema travel together in one request. The
model transcribes while already holding the column list, so acoustically ambiguous
speech resolves against real column names — *"filter by ridjun"* becomes `region`.
A separate speech-to-text stage would transcribe blind and hand the language model
a corrupted instruction. One call is also half the latency and half the cost.

**Structured output over parsing.** `response_mime_type="application/json"` plus
`response_schema=MacroPlan` makes prose responses structurally impossible. The
application contains no response-parsing code — no regex, no fence stripping, no
`try/except JSONDecodeError`.

**Role, not conversation.** The system instruction defines a compiler with hard rules:
`df`/`pd`/`np` only, no imports, no I/O, verbatim column names from the schema,
vectorised operations, under 25 lines.

**Ambiguity protocol.** When an instruction references a missing column, is genuinely
ambiguous, or would destroy data unintentionally, the model sets
`clarification_needed` and asks one specific question instead of guessing. The UI
surfaces the question and executes nothing.

**Operation ordering.** The model may reorder a multi-step instruction when a
different sequence is materially better, and must say so in its explanation. Example:
normalising `status` text *before* deduplication catches case-variant duplicates
(`"paid "`, `"PAID"`, `"Paid"`) that a literal reading of the user's order would miss.

**Risk classification.** Every plan is tagged `low`/`medium`/`high` by data impact —
derived columns are low, filters and null-fills are medium, drops and deduplication
are high. Surfaced as a coloured badge before approval.

**Reliability.** `ServerError` (503) is retried four times with exponential backoff
(1.5s → 12s). The API is a shared external dependency; transient saturation shouldn't
surface as an application failure. A model selector in the sidebar allows live
switching if a specific model becomes unavailable.

**Determinism.** Temperature defaults to 0.15. Code generation should be reproducible,
not creative.

---

## 5. Security model

An LLM writing code that a web application then executes is a remote code execution
vector. Generated code is treated as untrusted input at every stage.

### Layer 1 — static AST analysis

`validate_code` parses to an AST and walks every node before execution. Rejected:

- `Import` / `ImportFrom`
- `FunctionDef` / `ClassDef` / `Lambda` / `Global` / `Nonlocal`
- Any `Name` in the blocklist (`eval`, `exec`, `open`, `os`, `subprocess`, `pickle`, …)
- Any `Attribute` beginning with `_`
- Any `Attribute` in the method blocklist (`to_csv`, `read_sql`, `system`, …)

The dunder rule is the important one. It blocks the canonical Python sandbox escape —
`__class__.__mro__[1].__subclasses__()` — which reaches file and process classes
without ever using the word `import`. Blocking the *pattern* closes the whole family
rather than enumerating exploits.

### Layer 2 — restricted execution environment

Execution namespace contains `df`, `pd`, `np`, and a hand-built `__builtins__` map of
roughly twenty safe callables. Everything else is absent, not merely blocked.

### Layer 3 — isolation

Code runs against `df.copy(deep=True)`. The committed frame cannot be mutated by
generated code under any circumstances.

### Layer 4 — result validation

Output must be a DataFrame and must be non-empty. Catches semantically destructive
but syntactically innocent code such as `df = df[df['units'] > 99999]`.

### Layer 5 — human approval

No transformation commits without an explicit click on the rendered diff. Every
applied step is undoable.

### Verification

`check_executor.py` exercises ten attack vectors and one legitimate transformation.
All ten are blocked — eight by the static gate, two by runtime validation — while the
legitimate code executes and the original frame is confirmed unmutated.

![Sandbox verification](sandbox_test.png)

---

## 6. State management

Streamlit re-executes the entire script on every widget interaction. Anything not held
in `session_state` is destroyed each rerun.

| Key | Purpose |
|---|---|
| `df` | Committed working frame |
| `df_original` | As-uploaded copy, for full reset |
| `undo_stack` | List of `(frame, label)`, capped at 15 |
| `log` | Applied steps — the macro under construction |
| `pending` / `pending_preview` / `pending_diff` | Plan awaiting approval |
| `error` | Last error, rendered without terminating the run |

`st.form` batches the text area, audio input, and submit button into a single event,
so exactly one API call fires per user intent rather than one per keystroke.

---

## 7. Export design

**`macromate_pipeline.py`** — docstring header with provenance and step count, an
`INPUT_FILE` constant, each step's pandas code preceded by its label, risk level, and
plain-English explanation, then a `to_csv` and a shape print. Runs standalone.

**`MacroMate.bas`** — every step's VBA `Sub` concatenated, plus a generated
`RunAllMacroMateSteps` master routine calling each in sequence. Subs use header
lookups rather than hardcoded column letters, so they survive column reordering.

**`macromate_cleaned.xlsx`** — the current frame via openpyxl.

---

## 8. Deployment

Streamlit Community Cloud, Python 3.12, `master` branch. Dependencies are six
pure-Python or prebuilt-wheel packages — `st.audio_input` is native to Streamlit, so
the deployment carries no system-level audio dependencies (`ffmpeg`, `PyAudio`) that
would require an `apt` layer. The API key is injected through Cloud's secrets
manager; `.streamlit/secrets.toml` is gitignored and never committed.

---

## 9. Known limitations

- Single-sheet only; multi-sheet workbooks read the first sheet
- VBA output is generated, not executed or verified — complex reshapes emit an
  explanatory comment instead
- The undo stack holds full frame copies, so memory scales with steps × frame size
- Preview renders the first 250 rows; transformations apply to the full frame
- Google's API is a hard dependency — sustained outage disables the app

---

## 10. Future work

- Multi-sheet support with per-sheet schema profiling
- A macro library keyed by schema fingerprint, auto-suggesting saved pipelines on
  matching uploads
- Dry-run impact estimates surfaced before approval on high-risk operations
- Formula and named-range preservation in XLSX export
- Unit test suite over `core/` — the pure-function architecture already supports it