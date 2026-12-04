"""Compare models on a labelled set of worksheet photos and write an Excel experiment log.

Metrics (per model):
  read_accuracy      - share of answers transcribed exactly as the student wrote them
  autocorrect_rate   - of answers that were truly WRONG, share the model "read" as the CORRECT answer
                       (the most dangerous error: it hides a misconception from the teacher)
  diagnosis_accuracy - of truly wrong answers, share whose final label (rule or LLM) matches ground truth
  latency / tokens / cost per sheet

Usage:
  python eval/run_eval.py --models anthropic:claude-opus-5-5 anthropic:claude-haiku-5-5 gemini:gemini-flash-latest
  python eval/run_eval.py --perfect-reader      # no API: feeds ground truth to test the rule engine only
  python eval/run_eval.py --data data/real ...  # your own photos + labels.json in the same format
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv  # noqa: E402

from radar.answers import normalise, same_value  # noqa: E402
from radar.pipeline import (diagnose_unmatched, extract_sheet, grade, load_worksheet,  # noqa: E402
                            prepare_image)
from radar.providers import ModelError  # noqa: E402

load_dotenv(ROOT / ".env")


def run_model(spec: str, ws: dict, data_dir: Path, labels: dict, diagnose_with: str | None) -> tuple[list, list]:
    items, sheets = [], []
    all_rows = []
    for fn, truth in labels.items():
        if spec == "perfect-reader":
            reading = {"student_name": truth["student"],
                       "answers": [{"q": int(q), "answer_as_written": a, "working_shown": "",
                                    "legibility": "blank" if not a else "clear"}
                                   for q, a in truth["answers"].items()]}
            usage = {"latency_s": 0, "input_tokens": 0, "output_tokens": 0, "cost_usd": 0}
        else:
            jpeg = prepare_image((data_dir / fn).read_bytes())
            try:
                reading, usage = extract_sheet(spec, ws, jpeg)
            except ModelError as e:
                print(f"  {fn}: FAILED - {e}")
                sheets.append({"model": spec, "sheet": fn, "error": str(e)})
                continue
        rows = grade(ws, truth["student"], reading, sheet=fn)
        all_rows.extend(rows)
        sheets.append({"model": spec, "sheet": fn, "name_read": reading.get("student_name", ""),
                       "name_true": truth["student"], **{k: usage.get(k) for k in
                       ("latency_s", "input_tokens", "output_tokens", "cost_usd")}})
        print(f"  {fn}: {usage.get('latency_s')}s")

    diag_usage = None
    if diagnose_with:
        try:
            diag_usage = diagnose_unmatched(diagnose_with, ws, all_rows)
        except ModelError as e:
            print(f"  diagnosis FAILED - {e}")
    if diag_usage:
        sheets.append({"model": spec, "sheet": "(diagnosis call)", **{k: diag_usage.get(k) for k in
                       ("latency_s", "input_tokens", "output_tokens", "cost_usd")}})

    for r in all_rows:
        truth = labels[r["sheet"]]
        true_ans = truth["answers"].get(str(r["q"]), "")
        true_label = truth["misconceptions"].get(str(r["q"]))
        truly_wrong = bool(true_ans) and not same_value(true_ans, r["correct_answer"])
        items.append({
            "model": spec, "sheet": r["sheet"], "student": r["student"], "q": r["q"],
            "true_answer": true_ans, "answer_read": r["answer_read"],
            "read_ok": normalise(true_ans) == normalise(r["answer_read"]),
            "truly_wrong": truly_wrong,
            "autocorrected": truly_wrong and same_value(r["answer_read"], r["correct_answer"]),
            "true_label": true_label or "", "pred_label": r["label"], "label_source": r["label_source"],
            "label_ok": (true_label or "") == (r["label"] or "") if truly_wrong else None,
            "rationale": r["rationale"],
        })
    return items, sheets


def summarise(items: pd.DataFrame, sheets: pd.DataFrame) -> pd.DataFrame:
    out = []
    for spec, g in items.groupby("model"):
        s = sheets[(sheets["model"] == spec)]
        ok_sheets = s[s["sheet"].str.endswith(".jpg") & s.get("error", pd.Series(dtype=str)).isna()] \
            if "error" in s else s[s["sheet"].str.endswith(".jpg")]
        wrong = g[g["truly_wrong"]]
        out.append({
            "model": spec,
            "sheets_ok": len(ok_sheets),
            "items": len(g),
            "read_accuracy_%": round(100 * g["read_ok"].mean(), 1),
            "autocorrect_rate_%": round(100 * wrong["autocorrected"].mean(), 1) if len(wrong) else None,
            "diagnosis_accuracy_%": round(100 * wrong["label_ok"].astype(bool).mean(), 1) if len(wrong) else None,
            "avg_latency_s_per_sheet": round(ok_sheets["latency_s"].mean(), 2) if len(ok_sheets) else None,
            "total_cost_usd": round(s["cost_usd"].dropna().sum(), 4) if "cost_usd" in s else None,
        })
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "synthetic"))
    ap.add_argument("--worksheet", default=str(ROOT / "worksheets" / "grade5_diagnostic.json"))
    ap.add_argument("--models", nargs="*", default=[])
    ap.add_argument("--perfect-reader", action="store_true", help="skip vision; test rules on ground truth")
    ap.add_argument("--diagnose-with", default=None,
                    help="model spec for labelling unmatched wrong answers (default: same as reader)")
    ap.add_argument("--out", default=str(ROOT / "results" / "experiment_results.xlsx"))
    args = ap.parse_args()

    ws = load_worksheet(args.worksheet)
    data_dir = Path(args.data)
    labels = json.loads((data_dir / "labels.json").read_text(encoding="utf-8"))
    specs = (["perfect-reader"] if args.perfect_reader else []) + args.models
    if not specs:
        ap.error("give --models and/or --perfect-reader")

    all_items, all_sheets = [], []
    for spec in specs:
        print(f"== {spec}")
        diag = args.diagnose_with or (None if spec == "perfect-reader" else spec)
        items, sheets = run_model(spec, ws, data_dir, labels, diag)
        all_items += items
        all_sheets += sheets

    items_df, sheets_df = pd.DataFrame(all_items), pd.DataFrame(all_sheets)
    summary = summarise(items_df, sheets_df)
    print("\n", summary.to_string(index=False))

    notes = pd.DataFrame([{
        "date": dt.date.today().isoformat(), "dataset": str(data_dir), "models": ", ".join(specs),
        "what I tried": "", "what happened": "", "decision / next step": "",
    }])
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():  # keep earlier runs: append a timestamped copy instead of overwriting
        out = out.with_name(f"{out.stem}_{dt.datetime.now():%Y%m%d_%H%M%S}{out.suffix}")
    with pd.ExcelWriter(out, engine="openpyxl") as xw:
        summary.to_excel(xw, sheet_name="Summary", index=False)
        items_df.to_excel(xw, sheet_name="Per answer", index=False)
        sheets_df.to_excel(xw, sheet_name="Per sheet", index=False)
        items_df[items_df["truly_wrong"] & ~items_df["label_ok"].astype(bool)].to_excel(
            xw, sheet_name="Errors to inspect", index=False)
        notes.to_excel(xw, sheet_name="Experiment log", index=False)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
