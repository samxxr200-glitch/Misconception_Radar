"""Known misconceptions ("bugs") the radar can recognise.

Sources for these error patterns:
- Brown & Burton (1978), "Diagnostic models for procedural bugs in basic mathematical skills",
  Cognitive Science 2(2) - subtraction bugs are systematic, not random.
- Ashlock, "Error Patterns in Computation" - classroom catalogue of computation error patterns.
- Steinle & Stacey (decimal misconceptions research) - "longer is larger".
"""

MISCONCEPTIONS = {
    "SUB_SMALLER_FROM_LARGER": {
        "name": "Subtracts smaller digit from larger",
        "description": "In each column the student subtracts the smaller digit from the larger one, "
                       "whichever is on top, instead of regrouping (borrowing).",
    },
    "SUB_BORROW_NO_DECREMENT": {
        "name": "Borrows but forgets to reduce the next digit",
        "description": "The student adds 10 to the column that needs it, but does not take 1 away "
                       "from the column it was borrowed from.",
    },
    "SUB_BORROW_ACROSS_ZERO": {
        "name": "Cannot borrow across a zero",
        "description": "When borrowing from a 0, the student changes the 0 to 9 but does not take 1 "
                       "from the next digit to the left.",
    },
    "FRAC_ADD_ACROSS": {
        "name": "Adds tops and bottoms of fractions",
        "description": "Adds numerators together and denominators together (1/2 + 1/3 = 2/5), "
                       "treating a fraction as two separate whole numbers.",
    },
    "FRAC_DEN_PRODUCT": {
        "name": "Multiplies denominators but only adds numerators",
        "description": "Makes a common denominator by multiplying, but does not scale the numerators "
                       "(1/2 + 1/3 = 2/6).",
    },
    "DEC_LONGER_IS_LARGER": {
        "name": "Thinks a longer decimal is bigger",
        "description": "Treats the digits after the point like a whole number, so 0.45 > 0.5 "
                       "because 45 > 5.",
    },
    "DEC_MULT_POINT": {
        "name": "Places the decimal point as in addition",
        "description": "When multiplying decimals, keeps the same number of decimal places as one factor "
                       "(0.4 x 0.2 = 0.8) instead of adding the decimal places.",
    },
    "MULT_NO_PLACEHOLDER": {
        "name": "Forgets the place-holder zero in long multiplication",
        "description": "Multiplies by the tens digit but writes the result as if it were ones "
                       "(23 x 14 = 92 + 23 = 115).",
    },
    "OOO_LEFT_TO_RIGHT": {
        "name": "Works strictly left to right (ignores order of operations)",
        "description": "Does addition before multiplication because it comes first (6 + 4 x 3 = 30).",
    },
    "PLACE_VALUE_FACE": {
        "name": "Gives face value instead of place value",
        "description": "Says the value of the 7 in 4,072 is 7 rather than 70.",
    },
    # Non-misconception outcomes
    "SLIP": {
        "name": "Careless slip",
        "description": "A one-off calculation mistake with no systematic pattern (e.g. a times-table error).",
    },
    "OTHER": {
        "name": "Other / unrecognised error",
        "description": "Wrong answer that does not match a known pattern. Needs the teacher's judgement.",
    },
}

NON_MISCONCEPTIONS = {"SLIP", "OTHER"}


def name_of(mid: str) -> str:
    return MISCONCEPTIONS.get(mid, {}).get("name", mid)
