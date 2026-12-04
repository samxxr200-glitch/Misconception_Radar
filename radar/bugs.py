"""Buggy-procedure simulators.

Idea (from Brown & Burton, 1978): many maths errors are not random - students faithfully run a
*wrong procedure*. If we simulate the wrong procedure on the same question, we can predict the exact
wrong answer it produces. When a student's answer matches a prediction, we have a precise,
explainable diagnosis without asking an LLM to guess.
"""
from fractions import Fraction

from .answers import parse_value


def _digits(n: int, width: int) -> list[int]:
    """Least-significant digit first, zero-padded to width."""
    return [int(c) for c in str(n).zfill(width)][::-1]


def _from_digits(ds: list[int]) -> int:
    return int("".join(str(d) for d in ds[::-1]))


def sub_smaller_from_larger(a: int, b: int) -> int:
    w = len(str(max(a, b)))
    top, bot = _digits(a, w), _digits(b, w)
    return _from_digits([abs(t - u) for t, u in zip(top, bot)])


def sub_borrow_no_decrement(a: int, b: int) -> int:
    w = len(str(max(a, b)))
    top, bot = _digits(a, w), _digits(b, w)
    out = []
    for t, u in zip(top, bot):
        out.append(t + 10 - u if t < u else t - u)  # never decrements the next column
    return _from_digits(out)


def sub_borrow_across_zero(a: int, b: int) -> int:
    """Correct borrowing, except a 0 that is borrowed from becomes 9 and the borrow stops there."""
    w = len(str(max(a, b)))
    top, bot = _digits(a, w), _digits(b, w)
    out = []
    for i in range(w):
        if top[i] < bot[i]:
            top[i] += 10
            j = i + 1
            if j < w:
                if top[j] == 0:
                    top[j] = 9  # bug: does not continue to the next non-zero digit
                else:
                    top[j] -= 1
        out.append(top[i] - bot[i])
    return _from_digits(out)


def _frac(s: str) -> tuple[int, int]:
    n, d = str(s).split("/")
    return int(n), int(d)


def frac_add_across(a: str, b: str) -> str:
    (n1, d1), (n2, d2) = _frac(a), _frac(b)
    return f"{n1 + n2}/{d1 + d2}"


def frac_den_product(a: str, b: str) -> str:
    (n1, d1), (n2, d2) = _frac(a), _frac(b)
    return f"{n1 + n2}/{d1 * d2}"


def dec_longer_is_larger(a: str, b: str) -> str:
    da = len(a.split(".")[1]) if "." in a else 0
    db = len(b.split(".")[1]) if "." in b else 0
    return a if da > db else b


def dec_mult_point(a: str, b: str) -> str:
    """Multiply digits, then keep only as many decimal places as the longer factor."""
    da = len(a.split(".")[1]) if "." in a else 0
    db = len(b.split(".")[1]) if "." in b else 0
    ia, ib = int(a.replace(".", "")), int(b.replace(".", ""))
    places = max(da, db)
    return str(Fraction(ia * ib, 10 ** places).__float__())


def mult_no_placeholder(a: int, b: int) -> int:
    total = 0
    for d in str(b):  # each partial product written as if it were ones
        total += a * int(d)
    return total


def ooo_left_to_right(expr: str) -> str:
    tokens = expr.split()
    acc = Fraction(tokens[0])
    for op, val in zip(tokens[1::2], tokens[2::2]):
        v = Fraction(val)
        acc = {"+": acc + v, "-": acc - v, "*": acc * v, "/": acc / v}[op]
    return str(acc)


def place_value_face(number: int, digit: int) -> str:
    return str(digit)


def predictions(q: dict) -> dict[str, str]:
    """All bug predictions for a question, excluding any that happen to equal the right answer."""
    t = q["type"]
    preds: dict[str, str] = {}
    if t == "subtract":
        a, b = int(q["a"]), int(q["b"])
        preds = {
            "SUB_SMALLER_FROM_LARGER": str(sub_smaller_from_larger(a, b)),
            "SUB_BORROW_NO_DECREMENT": str(sub_borrow_no_decrement(a, b)),
            "SUB_BORROW_ACROSS_ZERO": str(sub_borrow_across_zero(a, b)),
        }
    elif t == "frac_add":
        preds = {
            "FRAC_ADD_ACROSS": frac_add_across(q["a"], q["b"]),
            "FRAC_DEN_PRODUCT": frac_den_product(q["a"], q["b"]),
        }
    elif t == "dec_compare":
        preds = {"DEC_LONGER_IS_LARGER": dec_longer_is_larger(q["a"], q["b"])}
    elif t == "dec_multiply":
        preds = {"DEC_MULT_POINT": dec_mult_point(q["a"], q["b"])}
    elif t == "multiply":
        preds = {"MULT_NO_PLACEHOLDER": str(mult_no_placeholder(int(q["a"]), int(q["b"])))}
    elif t == "order_ops":
        preds = {"OOO_LEFT_TO_RIGHT": ooo_left_to_right(q["expr"])}
    elif t == "place_value":
        preds = {"PLACE_VALUE_FACE": place_value_face(int(q["number"]), int(q["digit"]))}

    correct = parse_value(q["answer"])
    return {k: v for k, v in preds.items() if parse_value(v) != correct}


def match_bug(q: dict, student_answer: str) -> str | None:
    """Return the misconception id whose predicted answer equals the student's answer (by value)."""
    sv = parse_value(student_answer)
    if sv is None:
        return None
    for mid, pred in predictions(q).items():
        if parse_value(pred) == sv:
            return mid
    return None
