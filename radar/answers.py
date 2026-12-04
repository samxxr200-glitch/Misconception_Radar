"""Parse and compare student answers by numeric value."""
from fractions import Fraction
import re

_UNICODE_MINUS = {"−": "-", "–": "-", "—": "-"}


def parse_value(text: str | None) -> Fraction | None:
    """Turn '5/6', '0.08', '1,234', ' 70 ' into an exact Fraction. Returns None if not a number."""
    if text is None:
        return None
    s = str(text).strip()
    for k, v in _UNICODE_MINUS.items():
        s = s.replace(k, v)
    s = s.replace(",", "").replace(" ", "")
    if not s:
        return None
    if re.fullmatch(r"-?\d+/\d+", s):
        num, den = s.split("/")
        if int(den) == 0:
            return None
        return Fraction(int(num), int(den))
    if re.fullmatch(r"-?\d*\.?\d+", s):
        return Fraction(s)
    return None


def same_value(a: str | None, b: str | None) -> bool:
    va, vb = parse_value(a), parse_value(b)
    return va is not None and vb is not None and va == vb


def normalise(text: str | None) -> str:
    """Canonical string for transcription comparison (keeps 2/6 distinct from 1/3)."""
    if text is None:
        return ""
    s = str(text).strip().lower()
    for k, v in _UNICODE_MINUS.items():
        s = s.replace(k, v)
    s = s.replace(",", "").replace(" ", "")
    if re.fullmatch(r"-?\d*\.\d+", s):
        s = s.rstrip("0").rstrip(".") if "." in s else s
        if s.startswith("."):
            s = "0" + s
    return s
