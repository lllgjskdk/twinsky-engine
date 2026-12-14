"""One exact Vimshottari tree; dates are display values, never arithmetic inputs.

A dasha year is the Sun's true sidereal motion through 360°, as in JHora 8's defaults:
every MD/AD/PD boundary from 13 JHora exports lands on the same local date.
"""
from bisect import bisect_left, insort
import datetime as dt
import hashlib
import json
from fractions import Fraction

import numpy as np
import pytz
from twinsky_engine import ephemeris as swe

from .constants import VIMSHOTTARI_YEARS, DASHA_SEQUENCE
from .nakshatra import get_nakshatra
from .calculation_profile import CalculationProfile, VIMSHOTTARI_YEAR_DEFINITION
from .swiss_state import swiss_locked

FORMULA_VERSION = "vimshottari-solar-transit-3.0.0"
DAY_US = 86_400_000_000
EPOCH = dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc)
EPOCH_JD = 2440587.5
LEVELS = ("md", "ad", "pd", "sukshma", "prana")
SIDEREAL_YEAR_DAYS = 365.256363


def _microseconds(delta):
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def _utc(moment, display_tz):
    if moment.tzinfo is None:
        moment = (display_tz.localize(moment, is_dst=None) if hasattr(display_tz, "localize")
                  else moment.replace(tzinfo=display_tz))
    return moment.astimezone(dt.timezone.utc)


class SolarYearClock:
    """Maps exact dasha years since birth to UTC instants by the Sun's true sidereal longitude."""

    def __init__(self, birth_utc, ayanamsa="true_citra"):
        self.birth = birth_utc
        self.sidereal_mode = swe.SIDM_TRUE_CITRA if ayanamsa == "true_citra" else swe.SIDM_LAHIRI
        self.flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_TRUEPOS | swe.FLG_SPEED
        self.birth_jd = EPOCH_JD + _microseconds(birth_utc - EPOCH) / DAY_US
        self.cache = {Fraction(0): birth_utc}
        self.solved = [(0.0, self.birth_jd)]  # (years, jd), kept sorted for warm starts
        self.sun_at_birth = None

    @swiss_locked
    def instant(self, years):
        """The moment the Sun has advanced 360° × years from its birth longitude."""
        years = Fraction(years)
        if years in self.cache:
            return self.cache[years]
        swe.set_sid_mode(self.sidereal_mode)
        if self.sun_at_birth is None:
            self.sun_at_birth = swe.calc_ut(self.birth_jd, swe.SUN, self.flags)[0][0]
        value = float(years)
        index = bisect_left(self.solved, (value,))
        near_years, near_jd = min(self.solved[max(index - 1, 0):index + 1], key=lambda item: abs(item[0] - value))
        jd = near_jd + (value - near_years) * SIDEREAL_YEAR_DAYS
        target = self.sun_at_birth + 360.0 * value
        for _ in range(30):
            longitude, _, _, speed, _, _ = swe.calc_ut(jd, swe.SUN, self.flags)[0]
            miss = (target - longitude + 180.0) % 360.0 - 180.0
            jd += miss / speed
            if abs(miss) < 1e-9:  # ≈0.1 s of time
                break
        insort(self.solved, (value, jd))
        self.cache[years] = EPOCH + dt.timedelta(microseconds=round((jd - EPOCH_JD) * DAY_US))
        return self.cache[years]

    @swiss_locked
    def prime(self, years):
        """Solve many boundaries in one pass so instant() finds them cached.

        The same Newton step and stopping rule as instant(), applied to every
        boundary at once; one call per iteration instead of one per boundary."""
        todo = sorted({Fraction(y) for y in years}.difference(self.cache))
        if not todo:
            return
        swe.set_sid_mode(self.sidereal_mode)
        if self.sun_at_birth is None:
            self.sun_at_birth = swe.calc_ut(self.birth_jd, swe.SUN, self.flags)[0][0]
        value = np.array([float(y) for y in todo])
        jd = self.birth_jd + value * SIDEREAL_YEAR_DAYS
        target = self.sun_at_birth + 360.0 * value
        active = np.arange(len(todo))
        for _ in range(30):
            longitude, _, _, speed, _, _ = swe.calc_ut_many(jd[active], swe.SUN, self.flags)
            miss = (target[active] - longitude + 180.0) % 360.0 - 180.0
            jd[active] += miss / speed
            active = active[np.abs(miss) >= 1e-9]
            if not len(active):
                break
        for exact, moment in zip(todo, jd.tolist()):
            insort(self.solved, (float(exact), moment))
            self.cache[exact] = EPOCH + dt.timedelta(microseconds=round((moment - EPOCH_JD) * DAY_US))


def _boundaries(start_year, end_year, chain, depth, found):
    """Every year coordinate _period() will ask the clock for, by the same arithmetic."""
    found.update((start_year, end_year))
    if len(chain) < depth:
        first = DASHA_SEQUENCE.index(chain[-1])
        span = end_year - start_year
        cumulative, cursor = 0, start_year
        for i in range(9):
            lord = DASHA_SEQUENCE[(first + i) % 9]
            cumulative += VIMSHOTTARI_YEARS[lord]
            boundary = start_year + span * cumulative / 120
            _boundaries(cursor, boundary, chain + (lord,), depth, found)
            cursor = boundary


def _period(start_year, end_year, chain, profile, display_tz, depth, clock):
    level = LEVELS[len(chain) - 1]
    start, end = clock.instant(start_year), clock.instant(end_year)
    duration = _microseconds(end - start)
    identity_input = ["vimshottari", profile["fingerprint"], FORMULA_VERSION,
                      level, chain, _microseconds(start - EPOCH), _microseconds(end - EPOCH)]
    identity = hashlib.sha256(json.dumps(identity_input, separators=(",", ":")).encode()).hexdigest()
    local_start, local_end = start.astimezone(display_tz), end.astimezone(display_tz)
    result = {
        "system": "vimshottari", "level": level, "planet": chain[-1],
        "lord": chain[-1].lower(), "lord_chain": [lord.lower() for lord in chain],
        "period_id": identity, "period_fact_id": f"fact.vedic.timing.{level}.{identity}",
        "parent_period_id": None, "old_highlight_id": "vd.dasha." + ".".join(lord.lower() for lord in chain),
        "start_exact": start.isoformat(), "end_exact": end.isoformat(),
        "display_start": local_start.date().isoformat(), "display_end": local_end.date().isoformat(),
        "display_timezone": str(display_tz), "interval": "[start,end)",
        "start": local_start.date().isoformat(), "end": local_end.date().isoformat(),
        "duration_microseconds": duration, "days": duration / DAY_US,
        "formula_version": FORMULA_VERSION, "calculation_profile_id": profile["profile_id"],
        "calculation_profile_fingerprint": profile["fingerprint"], "subperiods": [],
    }
    if len(chain) < depth:
        first = DASHA_SEQUENCE.index(chain[-1])
        span = end_year - start_year
        cumulative, cursor = 0, start_year
        for i in range(9):
            lord = DASHA_SEQUENCE[(first + i) % 9]
            cumulative += VIMSHOTTARI_YEARS[lord]
            # Exact year fractions give adjoining children exactly one shared boundary instant.
            boundary = start_year + span * cumulative / 120
            child = _period(cursor, boundary, chain + (lord,), profile, display_tz, depth, clock)
            child["parent_period_id"] = identity
            result["subperiods"].append(child)
            cursor = boundary
    return result


def active_path(periods, moment):
    """Find the unique active MD/AD/PD using absolute UTC and [start, end)."""
    if moment.tzinfo is None:
        raise ValueError("active_path requires a timezone-aware instant")
    for period in periods:
        if dt.datetime.fromisoformat(period["start_exact"]) <= moment < dt.datetime.fromisoformat(period["end_exact"]):
            return [period] + active_path(period.get("subperiods", []), moment)
    return []


def calculate_dashas(moon_longitude, birth_dt, query_dt=None, *, calculation_profile=None, timezone_id=None,
                     canonical_moon=None):
    """Unrounded lunar fraction → exact dasha years → Sun-transit UTC instants → MD/AD/PD.

    Naive arguments are interpreted in the declared display timezone for legacy callers.
    Native natal callers provide canonical UTC birth and the resolved IANA timezone.
    The caller must have pointed Swiss Ephemeris at its ephemeris files.
    """
    profile = calculation_profile or CalculationProfile().to_dict()
    zone = pytz.timezone(timezone_id) if timezone_id else (birth_dt.tzinfo or dt.timezone.utc)
    birth = _utc(birth_dt, zone)
    query = _utc(query_dt, zone) if query_dt is not None else dt.datetime.now(dt.timezone.utc)
    nak = ({"lord": canonical_moon.nakshatra_lord,
            "elapsed_fraction": canonical_moon.nakshatra_elapsed_fraction}
           if canonical_moon is not None else get_nakshatra(moon_longitude))
    if canonical_moon is not None and (canonical_moon.planet != "Moon" or canonical_moon.sidereal_longitude != moon_longitude):
        raise ValueError("canonical_moon must be the same unrounded birth Moon")
    clock = SolarYearClock(birth, profile.get("ayanamsa", "true_citra"))
    lord = nak["lord"]
    elapsed = Fraction.from_float(nak["elapsed_fraction"]) * VIMSHOTTARI_YEARS[lord]
    cursor = -elapsed
    first = DASHA_SEQUENCE.index(lord)
    needed = set()
    for i in range(18):
        md_lord = DASHA_SEQUENCE[(first + i) % 9]
        _boundaries(cursor, cursor + VIMSHOTTARI_YEARS[md_lord], (md_lord,), 3, needed)
        cursor += VIMSHOTTARI_YEARS[md_lord]
        if cursor >= 120:
            break
    clock.prime(needed)
    cursor = -elapsed
    timeline = []
    for i in range(18):
        lord = DASHA_SEQUENCE[(first + i) % 9]
        end = cursor + VIMSHOTTARI_YEARS[lord]
        period = _period(cursor, end, (lord,), profile, zone, 3, clock)
        period["years"] = VIMSHOTTARI_YEARS[lord]
        timeline.append(period)
        cursor = end
        if cursor >= 120:
            break
    path = active_path(timeline, query)
    active = dict(zip(("maha", "antar", "pratyantar"), path))
    # Preserve old level-4/5 lookups without exposing an expanded five-level natal tree.
    if len(path) == 3:
        pd = path[-1]
        pd_years = _years_of(path, nak, first)
        chain = tuple(lord.title() for lord in pd["lord_chain"])
        needed = set()
        _boundaries(*pd_years, chain, 5, needed)
        clock.prime(needed)
        deeper = _period(*pd_years, chain, profile, zone, 5, clock)
        deep_path = active_path([deeper], query)
        active.update(dict(zip(("sukshma", "prana"), deep_path[1:])))
    first_end = clock.instant(VIMSHOTTARI_YEARS[nak["lord"]] - elapsed)
    return {**{key: active.get(key) for key in ("maha", "antar", "pratyantar", "sukshma", "prana")},
            "timeline": timeline, "formula_version": FORMULA_VERSION,
            "birth_nakshatra_elapsed_fraction": nak["elapsed_fraction"],
            "birth_balance_microseconds": _microseconds(first_end - birth),
            "birth_balance_fraction": 1.0 - nak["elapsed_fraction"],
            "year_definition": VIMSHOTTARI_YEAR_DEFINITION, "interval": "[start,end)"}


def _years_of(path, nak, first):
    """Exact year coordinates of the active PD, recomputed from its lord chain."""
    md, ad, pd = (p["planet"] for p in path)
    elapsed = Fraction.from_float(nak["elapsed_fraction"]) * VIMSHOTTARI_YEARS[nak["lord"]]
    start = -elapsed
    index = first
    while DASHA_SEQUENCE[index % 9] != md:
        start += VIMSHOTTARI_YEARS[DASHA_SEQUENCE[index % 9]]
        index += 1
    md_years = VIMSHOTTARI_YEARS[md]
    for chain_lord, child_lord, span in ((md, ad, md_years), (ad, pd, None)):
        if span is None:
            span = Fraction(md_years * VIMSHOTTARI_YEARS[ad], 120)
        position = DASHA_SEQUENCE.index(chain_lord)
        cumulative = 0
        for i in range(9):
            lord = DASHA_SEQUENCE[(position + i) % 9]
            if lord == child_lord:
                break
            cumulative += VIMSHOTTARI_YEARS[lord]
        start += span * Fraction(cumulative, 120)
    pd_span = Fraction(md_years * VIMSHOTTARI_YEARS[ad] * VIMSHOTTARI_YEARS[pd], 120 * 120)
    return start, start + pd_span
