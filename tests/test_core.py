"""Unit tests for the deterministic parts (no API calls). Run: python tests/test_core.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from radar import bugs  # noqa: E402
from radar.answers import normalise, parse_value, same_value  # noqa: E402
from radar.pipeline import aggregate, grade, load_worksheet  # noqa: E402

ws = load_worksheet(ROOT / "worksheets" / "grade5_diagnostic.json")
Q = {q["n"]: q for q in ws["questions"]}


def test_subtraction_bugs():
    assert bugs.sub_smaller_from_larger(642, 357) == 315
    assert bugs.sub_borrow_no_decrement(642, 357) == 395
    assert bugs.sub_smaller_from_larger(503, 278) == 375
    assert bugs.sub_borrow_no_decrement(503, 278) == 335
    assert bugs.sub_borrow_across_zero(503, 278) == 325
    # with no zero to borrow across, the across-zero bug gives the right answer -> not a prediction
    assert "SUB_BORROW_ACROSS_ZERO" not in bugs.predictions(Q[2])


def test_other_bugs():
    assert bugs.frac_add_across("1/2", "1/3") == "2/5"
    assert bugs.frac_den_product("1/2", "1/3") == "2/6"
    assert bugs.dec_longer_is_larger("0.5", "0.45") == "0.45"
    assert parse_value(bugs.dec_mult_point("0.4", "0.2")) == parse_value("0.8")
    assert bugs.mult_no_placeholder(23, 14) == 115
    assert parse_value(bugs.ooo_left_to_right("6 + 4 * 3")) == 30
    assert bugs.match_bug(Q[9], "7") == "PLACE_VALUE_FACE"


def test_answer_parsing():
    assert same_value("5/6", "10/12")
    assert same_value(" 0.50 ", "0.5")
    assert same_value("4,072", "4072")
    assert not same_value("2/6", "5/6")
    assert parse_value("seventy") is None
    assert normalise("0.50") == "0.5" and normalise(".5") == "0.5"


def test_grade_and_aggregate():
    reading = {"answers": [{"q": 1, "answer_as_written": "375", "working_shown": "", "legibility": "clear"},
                           {"q": 2, "answer_as_written": "315", "working_shown": "", "legibility": "clear"},
                           {"q": 3, "answer_as_written": "5/6", "working_shown": "", "legibility": "clear"},
                           {"q": 7, "answer_as_written": "312", "working_shown": "", "legibility": "unclear"}]}
    rows = grade(ws, "Test", reading)
    r = {x["q"]: x for x in rows}
    assert r[1]["label"] == "SUB_SMALLER_FROM_LARGER" and r[1]["label_source"] == "rule"
    assert r[3]["status"] == "correct"
    assert r[7]["status"] == "wrong" and r[7]["label"] == "" and r[7]["needs_review"]
    assert r[10]["status"] == "blank"
    rep = aggregate(ws, rows)
    top = rep["misconceptions"][0]
    assert top["id"] == "SUB_SMALLER_FROM_LARGER" and top["consistent_students"] == ["Test"]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
