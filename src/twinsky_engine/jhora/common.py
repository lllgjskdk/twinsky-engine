"""Shared inputs for the JHora systems: one record per chart, read from its astronomy context."""
from __future__ import annotations

from dataclasses import dataclass
import datetime as dt
from functools import cached_property

from twinsky_engine import ephemeris as swe
from twinsky_engine._vendor.dashaflow.dasha import EPOCH, EPOCH_JD, SolarYearClock, _microseconds, DAY_US
from twinsky_engine._vendor.dashaflow.swiss_state import swiss_locked
from twinsky_engine._vendor.dashaflow.vedic_calculator import calculate_varga_signs

SIGNS = ("aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius",
         "capricorn", "aquarius", "pisces")
GRAHAS = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu")
SEVEN = GRAHAS[:7]
LORD = ("mars", "venus", "mercury", "moon", "sun", "mercury", "venus", "mars", "jupiter", "saturn",
        "saturn", "jupiter")
# Scorpio and Aquarius have a second lord in JHora's Jaimini reckoning.
CO_LORD = {7: "ketu", 10: "rahu"}
EXALTATION = {"sun": 0, "moon": 1, "mars": 9, "mercury": 5, "jupiter": 3, "venus": 11, "saturn": 6,
              "rahu": 1, "ketu": 7}
DEBILITATION = {graha: (sign + 6) % 12 for graha, sign in EXALTATION.items()}
OWN = {"sun": (4,), "moon": (3,), "mars": (0, 7), "mercury": (2, 5), "jupiter": (8, 11), "venus": (1, 6),
       "saturn": (9, 10), "rahu": (10,), "ketu": (7,)}
MOOLATRIKONA = {"sun": 4, "moon": 1, "mars": 0, "mercury": 5, "jupiter": 8, "venus": 6, "saturn": 10}
# Rahu's and Ketu's dignities differ between the reference JHora installs: the first exalts them in
# Taurus and Scorpio, the second in Gemini and Sagittarius (its vaiseshikamsa counts). The last
# entry is the signs vaiseshikamsa counts as their own or exaltation.
NODE_SIGNS = {
    "taurus_scorpio": ({"rahu": 1, "ketu": 7}, {"rahu": {10, 5, 1}, "ketu": {7, 11}}),
    "gemini_sagittarius": ({"rahu": 2, "ketu": 8}, {"rahu": {10, 5, 2}, "ketu": {7, 8, 11}}),
}


def jaimini_aspects(sign: int) -> list[int]:
    """Rasi drishti: movable signs aspect the fixed signs except the next one, fixed signs the
    movable ones except the previous one, dual signs the other duals."""
    kind = sign % 3
    if kind == 0:
        return [s for s in range(12) if s % 3 == 1 and s != (sign + 1) % 12]
    if kind == 1:
        return [s for s in range(12) if s % 3 == 0 and s != (sign - 1) % 12]
    return [s for s in range(12) if s % 3 == 2 and s != sign]


class TropicalYearClock(SolarYearClock):
    """Years as the Sun's true tropical motion through 360°: JHora's year for every dasha
    except Vimshottari and its Tribhagi variation, which use the sidereal one."""

    def __init__(self, birth_utc):
        super().__init__(birth_utc)
        self.flags = swe.FLG_SWIEPH | swe.FLG_TRUEPOS | swe.FLG_SPEED


def jd_of(moment: dt.datetime) -> float:
    return EPOCH_JD + _microseconds(moment.astimezone(dt.timezone.utc) - EPOCH) / DAY_US


def moment_of(jd: float) -> dt.datetime:
    return EPOCH + dt.timedelta(microseconds=round((jd - EPOCH_JD) * DAY_US))


@dataclass(frozen=True)
class ChartInputs:
    """What every JHora system needs from one chart."""
    longitudes: dict          # sidereal longitude per graha, plus "lagna"
    tropical: dict            # tropical longitude per graha
    birth_utc: dt.datetime
    latitude: float
    longitude: float
    timezone: dt.tzinfo
    varga_profile: str
    # JHora's year for every dasha but Vimshottari and Tribhagi: "tropical" in the install the
    # first thirteen exports came from, "sidereal" in the reference second install.
    dasha_year: str = "tropical"
    # Arudha padas by degrees ("degree", first install) or by counting signs ("sign", second).
    arudha_method: str = "degree"
    # Lunar month names: "tropical_sun" (first install) or "sidereal_ingress" (second).
    month_rule: str = "tropical_sun"
    # Rahu and Ketu's exaltation signs: "taurus_scorpio" (first install) or "gemini_sagittarius".
    node_signs: str = "taurus_scorpio"

    @classmethod
    def from_chart(cls, chart) -> "ChartInputs":
        context = chart.calculation_config["astronomy_context"]
        sidereal = {g["planet"].lower(): float(g["sidereal_longitude"]) for g in context["grahas"]}
        sidereal["lagna"] = float(context["ascendant_longitude"])
        tropical = {g["planet"].lower(): float(g["tropical_longitude"]) for g in context["grahas"]}
        birth = dt.datetime.fromisoformat(context["birth_utc_datetime"])
        local = dt.datetime.fromisoformat(context["birth_local_datetime"])
        profile = chart.calculation_config.get("varga_profile")
        return cls(sidereal, tropical, birth, float(context["latitude"]), float(context["longitude"]),
                   local.tzinfo, profile or "jhora8_default_v1")

    @cached_property
    def exaltation(self) -> dict:
        return {**EXALTATION, **NODE_SIGNS[self.node_signs][0]}

    @cached_property
    def debilitation(self) -> dict:
        return {graha: (sign + 6) % 12 for graha, sign in self.exaltation.items()}

    @cached_property
    def vaiseshikamsa_signs(self) -> dict:
        return {**{g: set(OWN[g]) | {EXALTATION[g]} for g in SEVEN}, **NODE_SIGNS[self.node_signs][1]}

    def sign(self, body: str) -> int:
        return int(self.longitudes[body] // 30) % 12

    def varga_sign(self, longitude: float, division: str) -> int:
        """The sign a longitude falls in for a division ('d1'..'d60') at JHora's defaults."""
        if division == "d1":
            return int(longitude // 30) % 12
        return SIGNS.index(calculate_varga_signs(longitude % 360, self.varga_profile)[division + "_sign"].lower())

    @cached_property
    def sidereal_years(self) -> SolarYearClock:
        return SolarYearClock(self.birth_utc)

    @cached_property
    def tropical_years(self) -> SolarYearClock:
        """The year of the other dashas (named for the default, tropical)."""
        return SolarYearClock(self.birth_utc) if self.dasha_year == "sidereal" else TropicalYearClock(self.birth_utc)

    @swiss_locked
    def sun_rise(self, after_jd: float, setting: bool = False) -> float:
        """Next sunrise (or sunset) after a moment: the Sun's centre on the horizon, no refraction."""
        flags = (swe.CALC_SET if setting else swe.CALC_RISE) | swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION
        status, times = swe.rise_trans(after_jd, swe.SUN, flags, (self.longitude, self.latitude, 0.0))
        if status != 0:
            raise ValueError("the Sun does not rise or set at this latitude on this date")
        return times[0]
