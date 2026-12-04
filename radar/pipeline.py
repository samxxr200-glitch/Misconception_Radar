"""The Misconception Radar pipeline.

    photo --(vision model: transcribe only)--> answers as written
          --(code: exact grading against teacher's answer key)--> right / wrong
          --(code: buggy-procedure simulator)--> known misconception, if the wrong answer matches
          --(LLM: only for unmatched wrong answers)--> best-guess label, flagged for teacher review
          --(code: counting)--> class report: top misconceptions, who has them, how consistently
          --(LLM)--> 10-minute reteach activity per top misconception (teacher can edit)

Design rule: the model *reads* and *suggests*; code *grades* and *counts*; the teacher *decides*.
"""
from __future__ import annotations

import io
import json
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageOps

from . import bugs
from .answers import parse_value, same_value
from .providers import call_json
from .taxonomy import MISCONCEPTIONS, NON_MISCONCEPTIONS, name_of


# --------------------------------------------------------------------------- inputs
def load_worksheet(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def prepare_image(raw: bytes, max_side: int = 1600) -> bytes:
    """Fix phone-photo rotation (EXIF), drop alpha, downscale, re-encode as JPEG."""
    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=88)
    return buf.getvalue()


# --------------------------------------------------------------------------- step 1: read
EXTRACT_SCHEMA = {
    "type": "object",
    "properties": {
        "student_name": {"type": "string"},
        "answers": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "q": {"type": "integer"},
                    "answer_as_written": {"type": "string"},
                    "working_shown": {"type": "string"},
                    "legibility": {"type": "string", "enum": ["clear", "unclear", "blank"]},
                },
                "required": ["q", "answer_as_written", "working_shown", "legibility"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["student_name", "answers"],
    "additionalProperties": False,
}


def _extract_prompt(ws: dict) -> str:
    qs = "\n".join(f"  Q{q['n']}. {q['prompt']}" for q in ws["questions"])
    return f"""You are transcribing a primary-school student's handwritten worksheet for their teacher.

The worksheet has these printed questions:
{qs}

For EACH question, report exactly what the STUDENT wrote as their final answer.

Critical rules:
- Transcribe, do not solve. Children's answers are often WRONG - copy the wrong answer exactly.
  Never replace what is written with the correct answer. A correct-looking transcription of a wrong
  answer hides the child's misconception from the teacher, which is the worst possible error here.
- If an answer is crossed out and rewritten, use the final (not crossed out) answer.
- Write fractions as a/b (e.g. 2/5), decimals with a point (e.g. 0.45), no units or words.
- If nothing is written, use answer_as_written "" and legibility "blank".
- If you are not sure of a digit, give your best reading and set legibility "unclear".
- working_shown: briefly transcribe any working/scratch marks next to the answer, or "".
- student_name: the name written on the sheet, or "" if none.
Return one entry per question number."""


def extract_sheet(spec: str, ws: dict, jpeg: bytes) -> tuple[dict, dict]:
    data, usage = call_json(spec, _extract_prompt(ws), EXTRACT_SCHEMA, image_jpeg=jpeg, effort="medium")
    return data, usage


# --------------------------------------------------------------------------- step 2+3: grade & match
def grade(ws: dict, student: str, reading: dict, sheet: str = "") -> list[dict]:
    by_q = {int(a["q"]): a for a in reading.get("answers", [])}
    rows = []
    for q in ws["questions"]:
        a = by_q.get(q["n"], {"answer_as_written": "", "working_shown": "", "legibility": "blank"})
        ans = (a.get("answer_as_written") or "").strip()
        row = {
            "sheet": sheet, "student": student, "q": q["n"], "question": q["prompt"],
            "correct_answer": q["answer"], "answer_read": ans,
            "working": a.get("working_shown", ""), "legibility": a.get("legibility", "clear"),
            "status": None, "label": "", "label_source": "", "rationale": "", "needs_review": False,
        }
        if not ans or a.get("legibility") == "blank":
            row["status"] = "blank"
        elif same_value(ans, q["answer"]):
            row["status"] = "correct"
        else:
            row["status"] = "wrong"
            mid = bugs.match_bug(q, ans)
            if mid:
                row.update(label=mid, label_source="rule",
                           rationale=f"Answer {ans} is exactly what the '{name_of(mid)}' procedure produces.")
            elif parse_value(ans) is None:
                row["rationale"] = "Answer is not a number the system can parse."
        if row["legibility"] == "unclear":
            row["needs_review"] = True
        rows.append(row)
    return rows


# --------------------------------------------------------------------------- step 4: LLM for the rest
DIAGNOSE_SCHEMA = {
    "type": "object",
    "properties": {
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "integer"},
                    "label": {"type": "string", "enum": sorted(MISCONCEPTIONS.keys())},
                    "rationale": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                },
                "required": ["item_id", "label", "rationale", "confidence"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["items"],
    "additionalProperties": False,
}


def diagnose_unmatched(spec: str, ws: dict, rows: list[dict]) -> dict | None:
    """Ask an LLM to label wrong answers the rule engine could not explain. Mutates rows."""
    todo = [r for r in rows if r["status"] == "wrong" and not r["label"]]
    if not todo:
        return None
    # Context: what else did the same student do? Systematic errors show up across items.
    by_student = defaultdict(list)
    for r in rows:
        by_student[r["student"]].append(f"Q{r['q']}={r['answer_read'] or '(blank)'}"
                                        f"{'' if r['status'] != 'wrong' else ' [wrong]'}")
    taxonomy = "\n".join(f"- {k}: {v['description']}" for k, v in MISCONCEPTIONS.items())
    lines = []
    for i, r in enumerate(todo):
        lines.append(
            f"item_id={i} | student={r['student']} | Q{r['q']}: {r['question']} | correct={r['correct_answer']}"
            f" | student wrote={r['answer_read']!r} | working={r['working']!r}"
            f" | same student's other answers: {', '.join(by_student[r['student']])}")
    prompt = f"""You are helping a primary maths teacher understand WHY students got questions wrong.

Known error patterns:
{taxonomy}

For each wrong answer below, choose the single best label.
- Prefer a specific misconception only if the student's answer or working is genuinely consistent with it.
- Use SLIP for a one-off arithmetic slip (e.g. a times-table error) when the method looks right.
- Use OTHER when you cannot tell. Do not force a fit - the teacher will review every label.
- rationale: one short sentence a teacher can check against the student's work.

Wrong answers:
""" + "\n".join(lines)
    data, usage = call_json(spec, prompt, DIAGNOSE_SCHEMA, effort="medium")
    for it in data.get("items", []):
        i = int(it["item_id"])
        if 0 <= i < len(todo):
            todo[i].update(label=it["label"], label_source=f"llm ({it['confidence']})",
                           rationale=it["rationale"], needs_review=True)
    for r in todo:  # anything the model skipped
        if not r["label"]:
            r.update(label="OTHER", label_source="fallback", needs_review=True)
    return usage


# --------------------------------------------------------------------------- step 5: count
def aggregate(ws: dict, rows: list[dict]) -> dict:
    students = sorted({r["student"] for r in rows})
    per_q = {}
    for q in ws["questions"]:
        qr = [r for r in rows if r["q"] == q["n"]]
        per_q[q["n"]] = {
            "question": q["prompt"],
            "correct": sum(r["status"] == "correct" for r in qr),
            "wrong": sum(r["status"] == "wrong" for r in qr),
            "blank": sum(r["status"] == "blank" for r in qr),
        }
    mis = defaultdict(lambda: defaultdict(list))  # mid -> student -> [rows]
    for r in rows:
        if r["status"] == "wrong" and r["label"] and r["label"] not in NON_MISCONCEPTIONS:
            mis[r["label"]][r["student"]].append(r)

    ranked = []
    for mid, by_s in mis.items():
        consistent = sorted(s for s, rs in by_s.items() if len(rs) >= 2)
        examples = [f"{r['student']}: Q{r['q']} {r['question']} -> wrote {r['answer_read']}"
                    for rs in by_s.values() for r in rs][:4]
        ranked.append({
            "id": mid, "name": name_of(mid), "description": MISCONCEPTIONS.get(mid, {}).get("description", ""),
            "students": sorted(by_s), "n_students": len(by_s),
            "pct_class": round(100 * len(by_s) / max(1, len(students))),
            "consistent_students": consistent,
            "questions": sorted({r["q"] for rs in by_s.values() for r in rs}),
            "examples": examples,
            "from_rules": sum(r["label_source"] == "rule" for rs in by_s.values() for r in rs),
            "from_llm": sum(r["label_source"] != "rule" for rs in by_s.values() for r in rs),
        })
    ranked.sort(key=lambda m: (-m["n_students"], -len(m["consistent_students"]), m["id"]))

    scores = {s: sum(r["status"] == "correct" for r in rows if r["student"] == s) for s in students}
    other = [r for r in rows if r["status"] == "wrong" and r["label"] in NON_MISCONCEPTIONS]
    return {
        "n_students": len(students), "n_questions": len(ws["questions"]),
        "scores": scores, "per_question": per_q, "misconceptions": ranked,
        "slips_and_other": len(other),
        "needs_review": sum(bool(r["needs_review"]) and not r.get("reviewed") for r in rows),
    }


# --------------------------------------------------------------------------- step 6: what to do tomorrow
RETEACH_SCHEMA = {
    "type": "object",
    "properties": {
        "activities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "misconception_id": {"type": "string"},
                    "title": {"type": "string"},
                    "why_students_think_this": {"type": "string"},
                    "steps": {"type": "array", "items": {"type": "string"}},
                    "materials": {"type": "string"},
                    "check_question": {"type": "string"},
                    "check_answer": {"type": "string"},
                },
                "required": ["misconception_id", "title", "why_students_think_this", "steps",
                             "materials", "check_question", "check_answer"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["activities"],
    "additionalProperties": False,
}


def reteach_plan(spec: str, ws: dict, report: dict, language: str = "English", top_k: int = 3) -> tuple[dict, dict]:
    top = report["misconceptions"][:top_k]
    if not top:
        return {"activities": []}, {}
    desc = "\n".join(
        f"- {m['id']} ({m['name']}): {m['description']} {m['n_students']} of {report['n_students']} students. "
        f"Examples: {'; '.join(m['examples'][:2])}" for m in top)
    prompt = f"""You are an experienced primary maths teacher-trainer in Pakistan.
A Grade {ws.get('grade', '')} teacher's class showed these misconceptions on a diagnostic worksheet:
{desc}

For EACH misconception write one 10-minute whole-class reteach activity the teacher can run tomorrow.
Constraints: a government-school classroom of 40-60 children, a chalkboard, no projector, no devices.
Use cheap or free materials (matchsticks, bottle caps, paper strips, chalk) or none.
Address the misconception directly (show why the wrong method fails), not just re-explain the right method.
Steps: 4-6 short, concrete teacher actions. End with one quick check question and its answer.
Write everything in {language}. If the language is Urdu, use simple everyday Urdu, keep numbers as digits."""
    return call_json(spec, prompt, RETEACH_SCHEMA, effort="medium")
