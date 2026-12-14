"""Arudha padas as JHora 8 draws them on every divisional chart, by either of its two methods.

Degree method (the reference first JHora install): the cusp of house h is the ascendant's degree
+ 30°×(h−1); the pada lies as far beyond the house lord as the lord is beyond the cusp
(2×lord − cusp). If that lands within 15° of the cusp or of its opposite point, JHora moves it
on by 270° (the 10th from it). A divisional chart's arudha is the D-1 pada's longitude placed
in that division.

Sign method (the second install, Parasara's): count the signs from the house to its lord and
as many again from the lord; a pada in the house itself or its 7th moves to the 10th from
there. Each divisional chart counts with its own ascendant and placements.

Scorpio and Aquarius take the stronger of their two lords, judged in the chart being drawn.
"""
from __future__ import annotations

from .common import (CO_LORD, DEBILITATION, EXALTATION, GRAHAS, LORD, OWN, ChartInputs, jaimini_aspects)

NAMES = ("AL", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9", "A10", "A11", "UL")
DIVISIONS = ("d1", "d2", "d3", "d4", "d5", "d6", "d7", "d8", "d9", "d10", "d11", "d12", "d16", "d20",
             "d24", "d27", "d30", "d40", "d45", "d60")
# Inside a divisional chart, a co-lord in one of these signs is the weaker. Fitted on the second
# install's varga arudhas (Ketu in Taurus or Gemini lost to Mars, Rahu in Sagittarius beat
# Saturn); in D-1 JHora does not weigh it (export 21's Narayana and arudhas).
WEAK_SIGNS = {**{graha: {sign} for graha, sign in DEBILITATION.items()}, "ketu": {1, 2}, "rahu": {7}}


def stronger_lord(inputs: ChartInputs, first: str, second: str, sign: int, division: str = "d1") -> str:
    """JHora's choice between Scorpio's or Aquarius's two lords, criterion by criterion."""
    multiple = int(division[1:])

    def sign_of(graha):
        return inputs.sign(graha) if division == "d1" else inputs.varga_sign(inputs.longitudes[graha], division)
    a, b = sign_of(first), sign_of(second)
    # A lord in the sign itself gives way to the other one.
    if a == sign and b != sign:
        return second
    if b == sign and a != sign:
        return first

    def company(graha, where):
        return sum(sign_of(other) == where for other in GRAHAS if other != graha)

    def aspects(graha, where):
        sources = {"jupiter", "mercury", LORD[where]} - {graha}
        return sum(sign_of(src) == where or where in jaimini_aspects(sign_of(src)) for src in sources)

    def dignified(graha, where):
        return inputs.exaltation[graha] == where or where in OWN[graha]

    def not_weak(graha, where):
        return division == "d1" or where not in WEAK_SIGNS[graha]

    def advance(graha):
        degree = (inputs.longitudes[graha] * multiple) % 30
        return 30 - degree if graha in ("rahu", "ketu") else degree

    for score in (company, aspects, dignified, not_weak, lambda g, s: s % 3):
        x, y = score(first, a), score(second, b)
        if x != y:
            return first if x > y else second
    return first if advance(first) >= advance(second) else second


def arudha_longitude(inputs: ChartInputs, house: int) -> float:
    cusp = (inputs.longitudes["lagna"] + 30 * (house - 1)) % 360
    sign = int(cusp // 30)
    lord = stronger_lord(inputs, LORD[sign], CO_LORD[sign], sign) if sign in CO_LORD else LORD[sign]
    pada = (2 * inputs.longitudes[lord] - cusp) % 360
    offset = (pada - cusp) % 360
    if offset < 15 or offset >= 345 or 165 <= offset < 195:
        pada = (pada + 270) % 360
    return pada


def sign_arudhas(inputs: ChartInputs, division: str) -> dict:
    def sign_of(body):
        return inputs.sign(body) if division == "d1" else inputs.varga_sign(inputs.longitudes[body], division)
    lagna, padas = sign_of("lagna"), {}
    for house, name in enumerate(NAMES):
        cusp = (lagna + house) % 12
        lord = stronger_lord(inputs, LORD[cusp], CO_LORD[cusp], cusp, division) if cusp in CO_LORD else LORD[cusp]
        pada = (2 * sign_of(lord) - cusp) % 12
        padas[name] = (pada + 9) % 12 if pada in (cusp, (cusp + 6) % 12) else pada
    return padas


def arudhas(inputs: ChartInputs) -> dict:
    """{division: {"AL": sign index, ..., "UL": sign index}} for D-1 and the 19 divisions."""
    if inputs.arudha_method == "sign":
        return {division: sign_arudhas(inputs, division) for division in DIVISIONS}
    longitudes = {name: arudha_longitude(inputs, house) for house, name in enumerate(NAMES, start=1)}
    return {division: {name: inputs.varga_sign(longitude, division) for name, longitude in longitudes.items()}
            for division in DIVISIONS}
