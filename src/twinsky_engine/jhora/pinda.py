"""The ascendant's Ashtakavarga and the Rasi, Graha and Sodhya pindas JHora 8 prints."""
from __future__ import annotations

from twinsky_engine._vendor.dashaflow.ashtakavarga import calculate_ashtakavarga

from .common import SEVEN, SIGNS, ChartInputs

# Benefic places counted from each contributor for the ascendant's own chart ("As").
LAGNA_ASHTAKAVARGA = {"sun": (3, 4, 6, 10, 11, 12), "moon": (3, 6, 10, 11, 12), "mars": (1, 3, 6, 10, 11),
                      "mercury": (1, 2, 4, 6, 8, 10, 11), "jupiter": (1, 2, 4, 5, 6, 7, 9, 10, 11),
                      "venus": (1, 2, 3, 4, 5, 8, 9), "saturn": (1, 3, 4, 6, 10, 11), "lagna": (3, 6, 10, 11)}
SIGN_MULTIPLIERS = (7, 10, 8, 4, 10, 5, 7, 8, 9, 5, 11, 12)
GRAHA_MULTIPLIERS = {"sun": 5, "moon": 5, "mars": 8, "mercury": 5, "jupiter": 10, "venus": 7, "saturn": 5}
# Pairs of signs with one lord (Sun and Moon own one sign each).
SAME_LORD = ((0, 7), (1, 6), (2, 5), (8, 11), (9, 10))


def bhinnashtakavargas(inputs: ChartInputs) -> dict:
    """Points per sign for the ascendant and the seven planets."""
    planets = {graha.title(): inputs.sign(graha) for graha in SEVEN}
    raw = calculate_ashtakavarga(planets, inputs.sign("lagna"))["bhinnashtakavarga"]
    result = {graha: [raw[graha.title()][SIGNS[s].title()] for s in range(12)] for graha in SEVEN}
    lagna = [0] * 12
    for source, places in LAGNA_ASHTAKAVARGA.items():
        for place in places:
            lagna[(inputs.sign(source) + place - 1) % 12] += 1
    return {"lagna": lagna, **result}


def _trikona(points):
    points = list(points)
    for first in range(4):
        group = (first, first + 4, first + 8)
        lowest = min(points[i] for i in group)
        if lowest:
            for i in group:
                points[i] -= lowest
    return points


def _ekadhipatya(points, occupied):
    points = list(points)
    for x, y in SAME_LORD:
        if not points[x] or not points[y] or (occupied[x] and occupied[y]):
            continue
        if not occupied[x] and not occupied[y]:
            points[x] = points[y] = 0 if points[x] == points[y] else min(points[x], points[y])
            continue
        held, empty = (x, y) if occupied[x] else (y, x)
        points[empty] = points[held] if points[held] < points[empty] else 0
    return points


def pindas(inputs: ChartInputs) -> dict:
    """{body: {"rasi", "graha", "sodhya"}} for the ascendant and the seven planets."""
    occupied = [any(inputs.sign(graha) == s for graha in SEVEN) for s in range(12)]
    result = {}
    for body, points in bhinnashtakavargas(inputs).items():
        reduced = _ekadhipatya(_trikona(points), occupied)
        rasi = sum(reduced[s] * SIGN_MULTIPLIERS[s] for s in range(12))
        graha = sum(reduced[inputs.sign(planet)] * GRAHA_MULTIPLIERS[planet] for planet in SEVEN)
        result[body] = {"rasi": rasi, "graha": graha, "sodhya": rasi + graha}
    return result
