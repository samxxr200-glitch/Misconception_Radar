"""Generate (1) a printable blank worksheet and (2) SYNTHETIC filled worksheets with ground-truth labels.

Synthetic sheets use handwriting-style fonts, so they are much cleaner than real children's writing.
They exist to test the pipeline end-to-end - NOT as evidence that it works on real classrooms.

Usage:  python tools/make_samples.py
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from radar import bugs  # noqa: E402
from radar.pipeline import load_worksheet  # noqa: E402

FONTS = Path("C:/Windows/Fonts")
PRINT_FONT = FONTS / "arial.ttf"
PRINT_BOLD = FONTS / "arialbd.ttf"
HAND_FONTS = ["Inkfree.ttf", "segoepr.ttf", "segoesc.ttf", "comic.ttf"]
W, H = 1240, 1754  # A4 @150dpi


def render(ws: dict, name: str = "", answers: dict | None = None, seed: int = 0) -> Image.Image:
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    title_f = ImageFont.truetype(str(PRINT_BOLD), 46)
    f = ImageFont.truetype(str(PRINT_FONT), 36)
    d.text((90, 80), ws["title"], font=title_f, fill="black")
    d.text((90, 160), "Name: ______________________", font=f, fill="black")
    d.text((90, 215), "Write your answer on the line. Show working if you like.", font=ImageFont.truetype(str(PRINT_FONT), 26), fill="#333")
    hand = ImageFont.truetype(str(FONTS / HAND_FONTS[seed % len(HAND_FONTS)]), rnd.randint(44, 54))
    ink = rnd.choice(["#1a2a8a", "#14146e", "#222222", "#0b3d91"])
    if name:
        d.text((210 + rnd.randint(-5, 15), 140 + rnd.randint(-6, 6)), name, font=hand, fill=ink)
    y = 300
    for q in ws["questions"]:
        label = f"Q{q['n']}.  {q['prompt']}"
        d.text((90, y), label, font=f, fill="black")
        lw = d.textlength(label, font=f)
        line_x = max(90 + lw + 30, 760)
        d.line([(line_x, y + 45), (line_x + 300, y + 45)], fill="black", width=2)
        if answers and answers.get(q["n"]):
            d.text((line_x + 20 + rnd.randint(-10, 30), y - 26 + rnd.randint(-6, 4)),
                   answers[q["n"]], font=hand, fill=ink)
        y += 140
    if answers is not None:  # make it look a bit more like a phone photo
        img = img.rotate(rnd.uniform(-2.5, 2.5), expand=False, fillcolor=(235, 232, 225), resample=Image.BICUBIC)
        img = img.filter(ImageFilter.GaussianBlur(rnd.uniform(0.3, 0.9)))
        tint = Image.new("RGB", img.size, (rnd.randint(225, 245), rnd.randint(220, 240), rnd.randint(205, 230)))
        img = Image.blend(img, tint, 0.12)
    return img


def student_profiles(ws: dict) -> list[tuple[str, dict]]:
    """(name, {q: misconception_id | 'SLIP:<answer>' | 'OTHER:<answer>' | 'BLANK'}). Fictional students."""
    return [
        ("Ayesha", {}),
        ("Bilal", {1: "SUB_SMALLER_FROM_LARGER", 2: "SUB_SMALLER_FROM_LARGER", 3: "FRAC_ADD_ACROSS", 4: "FRAC_ADD_ACROSS"}),
        ("Fatima", {3: "FRAC_ADD_ACROSS", 4: "FRAC_ADD_ACROSS", 5: "DEC_LONGER_IS_LARGER", 6: "DEC_LONGER_IS_LARGER"}),
        ("Hamza", {1: "SUB_SMALLER_FROM_LARGER", 2: "SUB_SMALLER_FROM_LARGER", 8: "OOO_LEFT_TO_RIGHT"}),
        ("Zainab", {5: "DEC_LONGER_IS_LARGER", 6: "DEC_LONGER_IS_LARGER", 10: "DEC_MULT_POINT"}),
        ("Usman", {1: "SUB_BORROW_NO_DECREMENT", 2: "SUB_BORROW_NO_DECREMENT", 7: "MULT_NO_PLACEHOLDER"}),
        ("Maryam", {3: "FRAC_ADD_ACROSS", 4: "FRAC_ADD_ACROSS", 9: "PLACE_VALUE_FACE"}),
        ("Ali", {1: "SUB_BORROW_ACROSS_ZERO", 7: "SLIP:312"}),
        ("Hira", {10: "BLANK", 8: "SLIP:16"}),
        ("Saad", {1: "SUB_SMALLER_FROM_LARGER", 2: "SUB_SMALLER_FROM_LARGER", 3: "FRAC_ADD_ACROSS",
                  5: "DEC_LONGER_IS_LARGER", 6: "DEC_LONGER_IS_LARGER", 8: "OOO_LEFT_TO_RIGHT"}),
        ("Noor", {3: "FRAC_DEN_PRODUCT", 4: "FRAC_DEN_PRODUCT", 9: "OTHER:700"}),
        ("Ahmed", {8: "OOO_LEFT_TO_RIGHT", 7: "MULT_NO_PLACEHOLDER", 10: "DEC_MULT_POINT"}),
    ]


def answers_for(ws: dict, profile: dict) -> tuple[dict, dict]:
    answers, labels = {}, {}
    for q in ws["questions"]:
        spec = profile.get(q["n"])
        if spec is None:
            answers[q["n"]], labels[q["n"]] = q["answer"], None
        elif spec == "BLANK":
            answers[q["n"]], labels[q["n"]] = "", None
        elif ":" in spec:
            kind, ans = spec.split(":", 1)
            answers[q["n"]], labels[q["n"]] = ans, kind
        else:
            answers[q["n"]], labels[q["n"]] = bugs.predictions(q)[spec], spec
    return answers, labels


def main():
    ws = load_worksheet(ROOT / "worksheets" / "grade5_diagnostic.json")
    out = ROOT / "data" / "synthetic"
    out.mkdir(parents=True, exist_ok=True)

    blank = render(ws)
    (ROOT / "worksheets").mkdir(exist_ok=True)
    blank.save(ROOT / "worksheets" / "grade5_diagnostic_printable.pdf", "PDF", resolution=150)
    blank.save(ROOT / "worksheets" / "grade5_diagnostic_printable.png")

    labels = {}
    for i, (name, prof) in enumerate(student_profiles(ws)):
        answers, mis = answers_for(ws, prof)
        img = render(ws, name, answers, seed=i + 1)
        fn = f"{i + 1:02d}_{name.lower()}.jpg"
        img.save(out / fn, quality=82)
        labels[fn] = {"student": name,
                      "answers": {str(k): v for k, v in answers.items()},
                      "misconceptions": {str(k): v for k, v in mis.items()}}
    (out / "labels.json").write_text(json.dumps(labels, indent=2), encoding="utf-8")
    print(f"Wrote {len(labels)} synthetic sheets + labels.json to {out}")
    print(f"Printable worksheet: {ROOT / 'worksheets' / 'grade5_diagnostic_printable.pdf'}")


if __name__ == "__main__":
    main()
