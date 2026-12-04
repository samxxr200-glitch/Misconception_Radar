"""Misconception Radar - teacher-facing prototype.  Run:  streamlit run app.py"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from radar.pipeline import (aggregate, diagnose_unmatched, extract_sheet, grade, load_worksheet,
                            prepare_image, reteach_plan)
from radar.providers import ModelError, missing_key
from radar.taxonomy import MISCONCEPTIONS, name_of

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")
st.set_page_config(page_title="Misconception Radar", page_icon="🎯", layout="wide")

MODEL_CHOICES = [
    "anthropic:claude-opus-5-5",
    "anthropic:claude-sonnet-5-5",
    "anthropic:claude-haiku-5-5",
    "gemini:gemini-3.5-flash",
    "gemini:gemini-3.5-flash-lite",
    "gemini:gemini-3.8-flash",
]
DEFAULT_GEMINI = os.environ.get("RADAR_DEFAULT_MODEL", "gemini:gemini-3.5-flash")

# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.header("Settings")
    has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_gemini = bool(os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY"))
    with st.expander("API keys (kept only in this session)", expanded=not (has_anthropic or has_gemini)):
        st.caption("Free option: Gemini key from aistudio.google.com/apikey")
        gk = st.text_input("GEMINI_API_KEY", type="password")
        ak = st.text_input("ANTHROPIC_API_KEY", type="password")
        if ak:
            os.environ["ANTHROPIC_API_KEY"] = ak.strip()
            has_anthropic = True
        if gk:
            os.environ["GEMINI_API_KEY"] = gk.strip()
            has_gemini = True
    # default to a provider you actually have a key for
    default = 0 if has_anthropic or not has_gemini else MODEL_CHOICES.index(DEFAULT_GEMINI)
    reader = st.selectbox("Model for reading handwriting", MODEL_CHOICES, index=default)
    thinker = st.selectbox("Model for diagnosis & reteach", MODEL_CHOICES, index=default)
    custom = st.text_input("…or custom model spec (provider:model)", "")
    if custom.strip():
        reader = thinker = custom.strip()
    language = st.radio("Reteach plan language", ["English", "Urdu"], horizontal=True)
    st.caption("The model reads and suggests. Code grades and counts. **You decide.**")

st.title("🎯 Misconception Radar")
st.write("Photograph your class's worksheets. See **why** students got things wrong, "
         "**who** needs help with what, and a **10-minute activity** for tomorrow.")

# ---------------------------------------------------------------- 1. worksheet
st.subheader("1 · Worksheet & answer key")
ws_file = st.file_uploader("Custom worksheet JSON (optional)", type=["json"], key="ws")
ws = json.loads(ws_file.read()) if ws_file else load_worksheet(ROOT / "worksheets" / "grade5_diagnostic.json")
with st.expander(f"{ws['title']} — {len(ws['questions'])} questions (click to view key)"):
    st.dataframe(pd.DataFrame([{"Q": q["n"], "Question": q["prompt"], "Answer": q["answer"]}
                               for q in ws["questions"]]), hide_index=True, width="stretch")
    pdf = ROOT / "worksheets" / "grade5_diagnostic_printable.pdf"
    if pdf.exists():
        st.download_button("Download printable worksheet (PDF)", pdf.read_bytes(), pdf.name)

# ---------------------------------------------------------------- 2. photos
st.subheader("2 · Student work")
uploads = st.file_uploader("Photos of completed worksheets (one student per photo)",
                           type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True)
use_demo = st.checkbox("Use the 12 synthetic demo sheets instead (clearly not real students)")

images: list[tuple[str, bytes]] = []
if use_demo:
    demo = ROOT / "data" / "synthetic"
    images = [(p.name, p.read_bytes()) for p in sorted(demo.glob("*.jpg"))]
elif uploads:
    images = [(u.name, u.getvalue()) for u in uploads]

if images:
    cols = st.columns(min(6, len(images)))
    for i, (n, b) in enumerate(images[:6]):
        cols[i].image(b, caption=n, width="stretch")
    if len(images) > 6:
        st.caption(f"+ {len(images) - 6} more")

if st.button("🔍 Analyse class", type="primary", disabled=not images):
    for spec in {reader, thinker}:
        if missing_key(spec):
            st.error(missing_key(spec))
            st.stop()
    rows, usages = [], []
    prog = st.progress(0.0, text="Reading worksheets…")
    for i, (name, raw) in enumerate(images):
        try:
            reading, usage = extract_sheet(reader, ws, prepare_image(raw))
            usages.append(usage)
            student = reading.get("student_name") or Path(name).stem
            rows += grade(ws, student, reading, sheet=name)
        except ModelError as e:
            st.error(f"{name}: {e}")
        prog.progress((i + 1) / len(images), text=f"Read {i + 1}/{len(images)}")
    if rows:
        with st.spinner("Diagnosing answers the rule engine could not explain…"):
            try:
                u = diagnose_unmatched(thinker, ws, rows)
                if u:
                    usages.append(u)
            except ModelError as e:
                st.warning(f"Diagnosis step failed ({e}); unexplained answers left as OTHER.")
                for r in rows:
                    if r["status"] == "wrong" and not r["label"]:
                        r.update(label="OTHER", label_source="fallback", needs_review=True)
    st.session_state.update(rows=rows, usages=usages, plan=None)
    prog.empty()

# ---------------------------------------------------------------- 3. review
rows = st.session_state.get("rows")
if rows:
    st.subheader("3 · Check the machine's work")
    st.write("Rows marked **review** were read unclearly or labelled by the AI rather than an exact rule. "
             "Fix anything wrong — the report below updates from *your* corrections.")
    df = pd.DataFrame(rows)
    only_review = st.toggle("Show only rows that need review", value=True)
    label_opts = [""] + list(MISCONCEPTIONS.keys())
    view = df[df["needs_review"]] if only_review else df
    edited = st.data_editor(
        view[["student", "q", "question", "correct_answer", "answer_read", "status", "label",
              "label_source", "rationale", "needs_review"]],
        column_config={
            "answer_read": st.column_config.TextColumn("answer read (editable)"),
            "label": st.column_config.SelectboxColumn("misconception (editable)", options=label_opts),
            "status": st.column_config.SelectboxColumn("status", options=["correct", "wrong", "blank"]),
        },
        disabled=["student", "q", "question", "correct_answer", "label_source", "rationale"],
        hide_index=True, width="stretch", key="editor")
    # merge teacher edits back
    for idx, r in edited.iterrows():
        orig = rows[idx]
        if (r["answer_read"], r["label"], r["status"]) != (orig["answer_read"], orig["label"], orig["status"]):
            # keep needs_review unchanged so the filtered view (and the editor's row positions) stay stable
            orig.update(answer_read=r["answer_read"], label=r["label"], status=r["status"],
                        label_source="teacher", reviewed=True)

    # ------------------------------------------------------------ 4. report
    report = aggregate(ws, rows)
    st.subheader("4 · Class report")
    c = st.columns(4)
    c[0].metric("Students", report["n_students"])
    c[1].metric("Class average", f"{sum(report['scores'].values()) / max(1, report['n_students']):.1f} / {report['n_questions']}")
    c[2].metric("Misconceptions found", len(report["misconceptions"]))
    c[3].metric("Still need review", report["needs_review"])

    if report["misconceptions"]:
        chart = pd.DataFrame({"students": [m["n_students"] for m in report["misconceptions"]]},
                             index=[m["name"] for m in report["misconceptions"]])
        st.bar_chart(chart, horizontal=True)
        st.markdown("#### Top misconceptions → small groups for reteaching")
        for m in report["misconceptions"][:3]:
            with st.container(border=True):
                st.markdown(f"**{m['name']}** — {m['n_students']} students ({m['pct_class']}% of class), "
                            f"questions {', '.join('Q' + str(q) for q in m['questions'])}")
                st.caption(m["description"])
                st.write("**Group:** " + ", ".join(
                    f"{s}{' ✔︎consistent' if s in m['consistent_students'] else ''}" for s in m["students"]))
                st.caption("Evidence: " + " · ".join(m["examples"]) +
                           f"  |  labels from exact rules: {m['from_rules']}, from AI/teacher: {m['from_llm']}")
    else:
        st.success("No systematic misconceptions found.")

    with st.expander("Per question"):
        st.dataframe(pd.DataFrame.from_dict(report["per_question"], orient="index"), width="stretch")
    with st.expander("Per student"):
        st.dataframe(pd.Series(report["scores"], name="score").to_frame(), width="stretch")

    # ------------------------------------------------------------ 5. reteach
    st.subheader("5 · What to do tomorrow")
    if st.button("✏️ Draft 10-minute reteach activities", disabled=not report["misconceptions"]):
        with st.spinner("Drafting…"):
            try:
                plan, u = reteach_plan(thinker, ws, report, language=language)
                st.session_state["plan"] = plan
                st.session_state["usages"].append(u)
            except ModelError as e:
                st.error(str(e))
    plan = st.session_state.get("plan")
    if plan:
        st.caption("AI-drafted suggestions. Adapt them — you know your class.")
        for a in plan["activities"]:
            with st.container(border=True):
                st.markdown(f"**{a['title']}**  ·  _{name_of(a['misconception_id'])}_")
                st.write(a["why_students_think_this"])
                st.markdown("\n".join(f"{i + 1}. {s}" for i, s in enumerate(a["steps"])))
                st.caption(f"Materials: {a['materials']}")
                st.markdown(f"**Quick check:** {a['check_question']}  →  _{a['check_answer']}_")

    # ------------------------------------------------------------ export + cost
    st.download_button("⬇️ Download results (CSV)", pd.DataFrame(rows).to_csv(index=False).encode("utf-8"),
                       "misconception_radar_results.csv")
    st.download_button("⬇️ Download report (JSON)",
                       json.dumps({"report": report, "plan": plan}, indent=2, ensure_ascii=False).encode("utf-8"),
                       "misconception_radar_report.json")
    us = st.session_state.get("usages") or []
    if us:
        with st.expander("Model usage (latency, tokens, cost)"):
            st.dataframe(pd.DataFrame(us), width="stretch")
