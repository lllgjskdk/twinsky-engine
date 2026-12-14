"""The other dashas of a JHora 8 export, mahadashas with their antardashas.

Year: the Tribhagi variation of Vimshottari counts the Sun's sidereal revolutions like
Vimshottari itself; every other dasha counts tropical ones (TropicalYearClock).
Periods carry naive local datetimes, like VedicChart.dashas.
"""
from __future__ import annotations

from fractions import Fraction

from .common import SIGNS, ChartInputs

NAKSHATRA = Fraction(40, 3)
VIMSHOTTARI = ("ketu", "venus", "sun", "moon", "mars", "rahu", "jupiter", "saturn", "mercury")
VIMSHOTTARI_YEARS = dict(zip(VIMSHOTTARI, (7, 20, 6, 10, 7, 18, 16, 19, 17)))
# Yoginis Mangala..Sankata, with the planet JHora shows for each and its years (1..8).
YOGINI = ("moon", "sun", "jupiter", "mars", "mercury", "saturn", "venus", "rahu")
YOGINI_NAMES = ("Mangala", "Pingala", "Dhanya", "Bhramari", "Bhadrika", "Ulka", "Siddha", "Sankata")
ASHTOTTARI = ("sun", "moon", "mars", "mercury", "saturn", "jupiter", "rahu", "venus")
ASHTOTTARI_YEARS = dict(zip(ASHTOTTARI, (6, 15, 8, 17, 10, 19, 12, 21)))
# Each lord's nakshatras (0 = Aswini), from Ardra round.
ASHTOTTARI_GROUPS = (("sun", (5, 6, 7, 8)), ("moon", (9, 10, 11)), ("mars", (12, 13, 14, 15)),
                     ("mercury", (16, 17, 18)), ("saturn", (19, 20, 21)), ("jupiter", (22, 23, 24)),
                     ("rahu", (25, 26, 0, 1)), ("venus", (2, 3, 4)))
_KALACHAKRA_ABBR = ("Ar", "Ta", "Ge", "Cn", "Le", "Vi", "Li", "Sc", "Sg", "Cp", "Aq", "Pi")
# Kalachakra: savya and apasavya cycles of 36 signs (four padas of nine), and each sign's years.
SAVYA = tuple(_KALACHAKRA_ABBR.index(s) for s in (
    "Ar Ta Ge Cn Le Vi Li Sc Sg Cp Aq Pi Sc Li Vi Cn Le Ge Ta Ar Pi Aq Cp Sg Ar Ta Ge Cn Le Vi Li Sc Sg Cp Aq Pi"
).split())
APASAVYA = tuple(_KALACHAKRA_ABBR.index(s) for s in (
    "Sc Li Vi Cn Le Ge Ta Ar Pi Aq Cp Sg Ar Ta Ge Cn Le Vi Li Sc Sg Cp Aq Pi Sc Li Vi Cn Le Ge Ta Ar Pi Aq Cp Sg"
).split())
KALACHAKRA_YEARS = (7, 16, 9, 21, 5, 9, 16, 7, 10, 4, 4, 10)


def _moon(inputs: ChartInputs):
    moon = Fraction(inputs.longitudes["moon"])
    nakshatra = int(moon // NAKSHATRA)
    return moon, nakshatra, (moon - nakshatra * NAKSHATRA) / NAKSHATRA


def _build(inputs: ChartInputs, clock, start, mahadashas, display_name=None):
    """mahadashas: [(lord, years, [(sub_lord, sub_years), ...])] from the first period's start."""
    tz = inputs.timezone
    # Solve every boundary in one vectorised pass first; instant() then finds them cached.
    boundaries, cursor = set(), Fraction(start)
    for _, years, subs in mahadashas:
        boundaries.add(cursor)
        sub_cursor = cursor
        for _, sub_years in subs:
            sub_cursor += sub_years
            boundaries.add(sub_cursor)
        cursor += years
        boundaries.add(cursor)
    clock.prime(boundaries)

    def local(years):
        return clock.instant(years).astimezone(tz).replace(tzinfo=None)

    periods, cursor = [], Fraction(start)
    for lord, years, subs in mahadashas:
        sub_cursor, subperiods = cursor, []
        for sub_lord, sub_years in subs:
            subperiods.append({"level": "antardasha", "lord": sub_lord,
                               "name": display_name(sub_lord) if display_name else None,
                               "start": local(sub_cursor), "end": local(sub_cursor + sub_years)})
            sub_cursor += sub_years
        periods.append({"level": "mahadasha", "lord": lord, "name": display_name(lord) if display_name else None,
                        "years": float(years), "start": local(cursor), "end": local(cursor + years),
                        "subperiods": subperiods})
        cursor += years
    return periods


def tribhagi(inputs: ChartInputs) -> list:
    """Vimshottari at a third of each period, run three times round (27 mahadashas)."""
    _, nakshatra, elapsed = _moon(inputs)
    first = nakshatra % 9
    rows = []
    for i in range(27):
        lord = VIMSHOTTARI[(first + i) % 9]
        years = Fraction(VIMSHOTTARI_YEARS[lord], 3)
        k = VIMSHOTTARI.index(lord)
        subs = [(VIMSHOTTARI[(k + j) % 9],
                 Fraction(VIMSHOTTARI_YEARS[lord] * VIMSHOTTARI_YEARS[VIMSHOTTARI[(k + j) % 9]], 360))
                for j in range(9)]
        rows.append((lord, years, subs))
    return _build(inputs, inputs.sidereal_years, -elapsed * rows[0][1], rows)


def yogini(inputs: ChartInputs) -> list:
    """Eight yoginis of 1..8 years, three rounds; the first from (nakshatra number + 3) mod 8."""
    _, nakshatra, elapsed = _moon(inputs)
    first = (nakshatra + 3) % 8
    rows = []
    for i in range(24):
        index = (first + i) % 8
        subs = [(YOGINI[(index + j) % 8], Fraction((index + 1) * ((index + j) % 8 + 1), 36)) for j in range(8)]
        rows.append((YOGINI[index], Fraction(index + 1), subs))
    return _build(inputs, inputs.tropical_years, -elapsed * rows[0][1], rows,
                  display_name=lambda lord: YOGINI_NAMES[YOGINI.index(lord)])


def ashtottari(inputs: ChartInputs) -> list:
    """108-year cycle; the Moon's nakshatra group gives the first lord and how much of it is spent."""
    moon, nakshatra, _ = _moon(inputs)
    for lord, group in ASHTOTTARI_GROUPS:
        if nakshatra in group:
            spent = (group.index(nakshatra) + (moon - nakshatra * NAKSHATRA) / NAKSHATRA) / len(group)
            break
    first = ASHTOTTARI.index(lord)
    rows = []
    for i in range(8):
        md = ASHTOTTARI[(first + i) % 8]
        k = ASHTOTTARI.index(md)
        subs = [(ASHTOTTARI[(k + j) % 8],
                 Fraction(ASHTOTTARI_YEARS[md] * ASHTOTTARI_YEARS[ASHTOTTARI[(k + j) % 8]], 108)) for j in range(8)]
        rows.append((md, Fraction(ASHTOTTARI_YEARS[md]), subs))
    return _build(inputs, inputs.tropical_years, -spent * rows[0][1], rows)


def _kalachakra_antardashas(pada: int) -> list:
    nakshatra, quarter = (pada // 4) % 27, pada % 4
    group, position = nakshatra // 3, nakshatra % 3
    if group % 2 == 0:
        cycle = APASAVYA if position == 1 else SAVYA
        return [cycle[9 * quarter + t] for t in range(9)]
    cycle = APASAVYA if position == 0 else SAVYA
    return [cycle[35 - 9 * quarter - t] for t in range(9)]


def kalachakra_start(inputs: ChartInputs) -> dict:
    """The Moon's pada, its nine mahadasha signs and how far into the first one birth falls."""
    moon, nakshatra, _ = _moon(inputs)
    quarter_span = NAKSHATRA / 4
    within = moon - nakshatra * NAKSHATRA
    quarter = int(within // quarter_span)
    cycle = SAVYA if (nakshatra // 3) % 2 == 0 else APASAVYA
    index = (nakshatra % 3) * 4 + quarter
    signs = [cycle[(index + i) % 36] for i in range(9)]
    pada = nakshatra * 4 + quarter
    # The pada's own nine signs: Deha is the first and Jiva the last in a savya pada, the other
    # way round in an apasavya one (JHora's title on four apasavya exports).
    own = _kalachakra_antardashas(pada)
    deha, jiva = (own[0], own[-1]) if cycle is SAVYA else (own[-1], own[0])
    return {"pada": pada, "savya": cycle is SAVYA, "signs": signs,
            "elapsed": (within - quarter * quarter_span) / quarter_span,
            "paramayush": sum(KALACHAKRA_YEARS[s] for s in signs), "deha": deha, "jiva": jiva}


def kalachakra(inputs: ChartInputs) -> list:
    start = kalachakra_start(inputs)
    rows = []
    for i, sign in enumerate(start["signs"]):
        subs = _kalachakra_antardashas(start["pada"] + i)
        total = sum(KALACHAKRA_YEARS[s] for s in subs)
        rows.append((SIGNS[sign], Fraction(KALACHAKRA_YEARS[sign]),
                     [(SIGNS[s], Fraction(KALACHAKRA_YEARS[sign] * KALACHAKRA_YEARS[s], total)) for s in subs]))
    return _build(inputs, inputs.tropical_years, -start["elapsed"] * rows[0][1], rows)
