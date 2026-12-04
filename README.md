# 🎯 Misconception Radar

**Photos of a class's worksheets in → *why* students are wrong, *who* needs which help, and a 10-minute reteach activity out.**

Marking tells a teacher *who* got a question wrong. It doesn't tell them *why*, and the "why" decides what to teach tomorrow. A student who writes `642 − 357 = 315` doesn't need more practice. They're running a wrong procedure (taking the smaller digit from the larger in each column), and practice just reinforces it. Misconception Radar finds these patterns across the whole class and groups students by the misconception they share.

## How it works

```
photo ──► vision model: TRANSCRIBE ONLY ("copy wrong answers exactly")
      ──► code: grade against the teacher's answer key (exact fractions/decimals)
      ──► code: buggy-procedure simulator - does the wrong answer equal what a known
               wrong method produces? (Brown & Burton 1978)  → exact, explainable label
      ──► LLM: only for wrong answers no rule explains → suggested label, flagged for review
      ──► teacher reviews/edits flagged rows
      ──► code: count → top misconceptions, student groups, "consistent" (≥2 items) vs one-off
      ──► LLM: 10-minute chalkboard-only reteach activity per top misconception (English/Urdu)
```

**Design rule: the model reads and suggests, code grades and counts, the teacher decides.**
LLMs are unreliable at arithmetic and counting, and a silently wrong diagnosis is worse than none. So the model never decides right or wrong, and it never does the counting.

## Run it

```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # add ANTHROPIC_API_KEY and/or GEMINI_API_KEY (free tier)
streamlit run app.py
```

Tick **"Use the 12 synthetic demo sheets"** to try it immediately, or upload real photos of the printable worksheet (`worksheets/grade5_diagnostic_printable.pdf`).

## Evaluate models

```bash
python eval/run_eval.py --perfect-reader                       # rule engine only, no API
python eval/run_eval.py --models anthropic:claude-opus-5-5 anthropic:claude-haiku-5-5 gemini:gemini-3.5-flash gemini:gemini-3.5-flash-lite
python eval/run_eval.py --data data/real --models ...          # your own labelled photos
```

Writes `results/experiment_results*.xlsx` with these metrics: read accuracy, **auto-correct rate** (the model "reads" a wrong answer as the correct one, which hides the misconception), diagnosis accuracy, latency and cost.

## Layout

| Path | What |
|---|---|
| `radar/bugs.py` | Simulators for 10 wrong procedures (subtraction, fractions, decimals, multiplication, order of operations, place value) |
| `radar/pipeline.py` | Read → grade → match → diagnose → aggregate → reteach |
| `radar/providers.py` | Anthropic + Gemini wrappers with structured JSON output |
| `radar/taxonomy.py` | Misconception definitions and research sources |
| `app.py` | Teacher UI (Streamlit) |
| `eval/run_eval.py` | Model comparison → Excel |
| `tools/make_samples.py` | Printable worksheet + synthetic labelled test sheets |
| `tests/test_core.py` | Unit tests for the deterministic parts |

## Honest limitations
- The 12 demo sheets are **synthetic** (computer handwriting fonts). They test the pipeline, not real-world accuracy.
- The rule engine only knows the misconceptions in `taxonomy.py`. Anything else goes to the LLM and is flagged for the teacher.
- One student per photo; English numerals only; no Urdu-script answers yet.
