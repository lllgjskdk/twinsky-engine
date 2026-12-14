"""JHora 8's sign (Jaimini) dashas: Narayana, Lagna Kendradi, Shoola, Niryana Shoola, Drig,
Sudasa and Moola. Years are tropical solar years, like every dasha except Vimshottari.

Decoded from the reference exports and checked on eleven full ones from two JHora installs, plus
export 14, whose PDF is lost but whose dasha sequences survive in the research notes
(docs/JHORA_PARITY.md). Moola still differs on export 56, where JHora puts Scorpio before
Aquarius against the group order below.
"""
from __future__ import annotations

from fractions import Fraction
from functools import cmp_to_key

from .arudha import stronger_lord
from .common import (CO_LORD, DEBILITATION, EXALTATION, GRAHAS, LORD, MOOLATRIKONA, OWN, SIGNS, ChartInputs,
                     jaimini_aspects)
from .dashas import NAKSHATRA, VIMSHOTTARI_YEARS, _build

# Aries, Taurus, Gemini, Libra, Scorpio, Sagittarius count forward ("savya"); the others back.
SAVYA = frozenset({0, 1, 2, 6, 7, 8})
# How JHora weighs two signs, fitted on all eleven full exports of both installs: more planets
# (Rahu and Ketu not counted); more of Jupiter, Mercury and the sign's (stronger) lord joined
# with or aspecting it; more exalted planets in it; its lord in a sign of the other oddity; its
# lord exalted or in own sign; its lord further on in its sign.
SIGN_STRENGTH = ("count_planets", "lord_aspect", "exalted_in", "lord_oddity", "lord_dignity", "lord_degree")
# Sudasa heads each group of four with its strongest sign by another order: here a lord in its
# own sign counts for the sign and a debilitated one against it, exaltation not (all eleven).
SUDASA_LEAD = ("count_planets", "lord_own", "lord_aspect", "exalted_in", "lord_degree")
# Moola starts from the sign holding the most grahas, Rahu and Ketu counted; on a tie, the one
# holding the naturally strongest graha (all twelve exports; export 14, a tie between Capricorn's
# Moon and Virgo's Venus, is the one the earlier exaltation-then-modality order got wrong).
MOOLA_STRENGTH = ("count", "best_natural", "lord_degree")
# Naisargika (natural) strength order: Sun, Moon, Venus, Jupiter, Mercury, Mars, Saturn.
NATURAL_STRENGTH = {"sun": 7, "moon": 6, "venus": 5, "jupiter": 4, "mercury": 3, "mars": 2, "saturn": 1,
                    "rahu": 0, "ketu": 0}


def lords_of(sign: int) -> list:
    return [LORD[sign]] + ([CO_LORD[sign]] if sign in CO_LORD else [])


def _feature(inputs: ChartInputs, sign: int, rule: str):
    residents = [g for g in GRAHAS if inputs.sign(g) == sign]
    if rule == "count":
        return len(residents)
    if rule == "count_planets":
        return len([g for g in residents if g not in ("rahu", "ketu")])
    if rule == "exalted_in":
        return sum(inputs.exaltation[g] == sign for g in residents)
    if rule == "best_natural":
        return max((NATURAL_STRENGTH[g] for g in residents), default=-1)
    if rule in ("lord_dignity", "lord_standing"):
        total = 0
        for lord in lords_of(sign):
            where = inputs.sign(lord)
            total += inputs.exaltation[lord] == where or where in OWN[lord] or MOOLATRIKONA.get(lord) == where
            if rule == "lord_standing":
                total -= inputs.debilitation[lord] == where
        return total
    if rule == "lord_own":
        return sum((inputs.sign(lord) in OWN[lord] or MOOLATRIKONA.get(lord) == inputs.sign(lord))
                   - (inputs.debilitation[lord] == inputs.sign(lord)) for lord in lords_of(sign))
    if rule == "lord_aspect":
        sources = {"jupiter", "mercury", _lord(inputs, sign)}
        return sum(inputs.sign(g) == sign or sign in jaimini_aspects(inputs.sign(g)) for g in sources)
    if rule == "lord_oddity":
        return int(inputs.sign(_lord(inputs, sign)) % 2 != sign % 2)
    if rule == "lord_degree":
        return inputs.longitudes[LORD[sign]] % 30
    raise ValueError(rule)


def stronger_sign(inputs: ChartInputs, a: int, b: int, chain=SIGN_STRENGTH) -> int:
    for rule in chain:
        x, y = _feature(inputs, a, rule), _feature(inputs, b, rule)
        if x != y:
            return a if x > y else b
    return a


def _lord(inputs: ChartInputs, sign: int) -> str:
    lords = lords_of(sign)
    return lords[0] if len(lords) == 1 else stronger_lord(inputs, lords[0], lords[1], sign)


def narayana_years(inputs: ChartInputs, sign: int) -> int:
    """Signs from the dasha sign to its lord (forward for savya signs, else backward); 12 when the
    lord is in the sign; one more for an exalted lord, one less for a debilitated one."""
    lord = _lord(inputs, sign)
    where = inputs.sign(lord)
    count = (where - sign) % 12 if sign in SAVYA else (sign - where) % 12
    if count == 0:
        return 12
    return count + (inputs.exaltation[lord] == where) - (inputs.debilitation[lord] == where)


def _saturn_ketu(inputs: ChartInputs, sign: int, forward: bool) -> bool:
    """Ketu in the sign reverses the direction; otherwise Saturn in it makes it forward."""
    if inputs.sign("ketu") == sign:
        return not forward
    if inputs.sign("saturn") == sign:
        return True
    return forward


def _walk(start: int, forward: bool, steps) -> list:
    out = [start]
    for step in steps[:11]:
        out.append((out[-1] + (step if forward else -step)) % 12)
    return out


def _narayana_antardashas(inputs: ChartInputs, sign: int) -> list:
    """From the sign holding the lord of the stronger of the sign and its 7th."""
    strong = stronger_sign(inputs, sign, (sign + 6) % 12)
    paka = inputs.sign(_lord(inputs, strong))
    forward = _saturn_ketu(inputs, strong, paka % 2 == 0)
    return [(paka + (k if forward else -k)) % 12 for k in range(12)]


def _equal(years, signs):
    return [(SIGNS[s], Fraction(years, len(signs))) for s in signs]


def _sign_rows(inputs: ChartInputs, order, years_of, antardashas_of):
    return [(SIGNS[s], Fraction(years_of(s)), _equal(years_of(s), antardashas_of(s))) for s in order]


def narayana(inputs: ChartInputs) -> list:
    lagna = inputs.sign("lagna")
    start = stronger_sign(inputs, lagna, (lagna + 6) % 12)
    if inputs.sign("saturn") == start:
        order = _walk(start, True, [1] * 11)
    else:
        forward = (start + 8) % 12 in SAVYA
        if inputs.sign("ketu") == start:
            forward = not forward
        steps = ([1] * 11, [5] * 11, [4, 4, 1] * 4)[start % 3]
        order = _walk(start, forward, steps)
    rows = _sign_rows(inputs, order, lambda s: narayana_years(inputs, s), lambda s: _narayana_antardashas(inputs, s))
    return _build(inputs, inputs.tropical_years, 0, rows)


def lagna_kendradi(inputs: ChartInputs) -> list:
    lagna = inputs.sign("lagna")
    start = stronger_sign(inputs, lagna, (lagna + 6) % 12)
    forward = _saturn_ketu(inputs, start, start % 2 == 0)
    order = [(start + (k if forward else -k)) % 12 for k in (0, 3, 6, 9, 1, 4, 7, 10, 2, 5, 8, 11)]
    rows = _sign_rows(inputs, order, lambda s: narayana_years(inputs, s), lambda s: _narayana_antardashas(inputs, s))
    return _build(inputs, inputs.tropical_years, 0, rows)


def shoola(inputs: ChartInputs) -> list:
    lagna = inputs.sign("lagna")
    start = stronger_sign(inputs, lagna, (lagna + 6) % 12)

    def antardashas(sign):
        first = stronger_sign(inputs, sign, (sign + 6) % 12)
        return [(first + k) % 12 for k in range(12)]
    rows = _sign_rows(inputs, [(start + i) % 12 for i in range(12)], lambda s: 9, antardashas)
    return _build(inputs, inputs.tropical_years, 0, rows)


def niryana_shoola(inputs: ChartInputs) -> list:
    lagna = inputs.sign("lagna")
    second, eighth = (lagna + 1) % 12, (lagna + 7) % 12
    start = stronger_sign(inputs, second, eighth)
    # Odd signs run forward, even ones backward; Ketu in the sign reverses that, otherwise
    # Saturn in it makes it run forward (all eleven exports).
    forward = start % 2 == 0
    if inputs.sign("ketu") == start:
        forward = not forward
    elif inputs.sign("saturn") == start:
        forward = True
    order = [(start + (i if forward else -i)) % 12 for i in range(12)]
    rows = _sign_rows(inputs, order, lambda s: (7, 8, 9)[s % 3], lambda s: _narayana_antardashas(inputs, s))
    return _build(inputs, inputs.tropical_years, 0, rows)


def drig(inputs: ChartInputs) -> list:
    """The 9th, 10th and 11th signs, each followed by the signs it aspects."""
    lagna = inputs.sign("lagna")
    order = []
    for g in range(3):
        head = (lagna + 8 + g) % 12
        aspected = sorted(jaimini_aspects(head), key=lambda s: (s - head) % 12)
        kind = head % 3
        forward = kind == 1 or (kind == 2 and head % 2 == 0)
        order += [head] + (aspected if forward else aspected[::-1])

    def antardashas(sign):
        strong = stronger_sign(inputs, sign, (sign + 6) % 12)
        steps = ([1] * 11, [5] * 11, [3, 3, 3, 7] * 3)[strong % 3]
        return _walk(strong, strong % 2 == 0, steps)
    rows = _sign_rows(inputs, order, lambda s: (7, 8, 9)[s % 3], antardashas)
    return _build(inputs, inputs.tropical_years, 0, rows)


def sree_lagna(inputs: ChartInputs) -> float:
    """Ascendant + the Moon's progress through its nakshatra, as a fraction of the zodiac."""
    moon = inputs.longitudes["moon"]
    span = float(NAKSHATRA)
    return (inputs.longitudes["lagna"] + (moon % span) / span * 360) % 360


def sudasa(inputs: ChartInputs) -> list:
    sl = sree_lagna(inputs)
    first = int(sl // 30)
    forward = first % 2 == 0
    order = []
    for g in range(3):
        group = [(first + g + 3 * k) % 12 for k in range(4)]
        lead = group[0]
        for s in group[1:]:
            lead = stronger_sign(inputs, lead, s, SUDASA_LEAD)
        i = group.index(lead)
        order += [group[(i + k) % 4] if forward else group[(i - k) % 4] for k in range(4)]

    def antardashas(sign):
        strong = stronger_sign(inputs, sign, (sign + 6) % 12)
        forward_ad = _saturn_ketu(inputs, strong, strong % 2 == 0)
        return [(strong + (k if forward_ad else -k)) % 12 for k in range(12)]

    years = {s: narayana_years(inputs, s) for s in order}
    remaining = Fraction((30 - sl % 30) / 30)
    rows = []
    for index, sign in enumerate(order):
        span = years[sign] * remaining if index == 0 else Fraction(years[sign])
        rows.append((SIGNS[sign], span, _equal(span, antardashas(sign))))
    return _build(inputs, inputs.tropical_years, 0, rows)


def moola_years(inputs: ChartInputs, graha: str) -> int:
    where = inputs.sign(graha)
    moolatrikona = MOOLATRIKONA.get(graha, OWN[graha][0])
    count = (moolatrikona - where) % 12
    count = 12 if count == 0 else count + (inputs.exaltation[graha] == where) - (inputs.debilitation[graha] == where)
    years = abs(VIMSHOTTARI_YEARS[graha] - count)
    return years or VIMSHOTTARI_YEARS[graha]


# Within each group Moola lists signs with more grahas first, then by their best graha's
# dignity, Jupiter/Mercury/lord aspects, lord in a sign of the other oddity, lord's degree
# (eleven of twelve exports; export 56 puts Scorpio before Aquarius against this).
MOOLA_GROUP_ORDER = ("count", "best_dignity", "lord_aspect", "lord_oddity", "lord_degree")


def _graha_rank(inputs: ChartInputs, graha: str):
    where = inputs.sign(graha)
    dignity = (3 if inputs.exaltation[graha] == where else 2 if where in OWN[graha] or MOOLATRIKONA.get(graha) == where
               else 0 if inputs.debilitation[graha] == where else 1)
    degree = inputs.longitudes[graha] % 30
    return dignity, 30 - degree if graha in ("rahu", "ketu") else degree


def moola(inputs: ChartInputs) -> list:
    def compare(a, b):
        return 0 if a == b else (-1 if stronger_sign(inputs, a, b, MOOLA_STRENGTH) == a else 1)

    occupied = sorted({inputs.sign(g) for g in GRAHAS}, key=cmp_to_key(compare))
    start = occupied[0]
    # Odd signs forward, even ones backward; Ketu in the sign makes it backward, else Saturn forward.
    forward = False if inputs.sign("ketu") == start else True if inputs.sign("saturn") == start else start % 2 == 0

    def group_key(sign):
        values = []
        for rule in MOOLA_GROUP_ORDER:
            if rule == "best_dignity":
                values.append(max(_graha_rank(inputs, g)[0] for g in GRAHAS if inputs.sign(g) == sign))
            else:
                values.append(_feature(inputs, sign, rule))
        return sign == start, tuple(values)

    order = []
    for group in ((0, 1, 2) if forward else (0, 2, 1)):
        for sign in sorted((s for s in occupied if (s - start) % 3 == group), key=group_key, reverse=True):
            order += sorted((g for g in GRAHAS if inputs.sign(g) == sign), key=lambda g: _graha_rank(inputs, g),
                            reverse=True)
    years = {g: moola_years(inputs, g) for g in order}
    total = sum(years.values())
    rows = []
    for i, graha in enumerate(order):
        subs = [(order[(i + k) % 9], Fraction(years[graha] * years[order[(i + k) % 9]], total)) for k in range(9)]
        rows.append((graha, Fraction(years[graha]), subs))
    return _build(inputs, inputs.tropical_years, 0, rows)
