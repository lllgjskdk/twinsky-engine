"""The birth panchanga line JHora 8 prints at the top of an export.

"Lunar day: <year> <month> <paksha> <tithi> (x% left)", "Nakshatra: <name> (x% left)" and
"<weekday>, <yoga> Yoga, <karana> Karana, <lord> Hora". Names are JHora's spellings.
"""
from __future__ import annotations

from twinsky_engine import ephemeris as swe
from twinsky_engine._vendor.dashaflow.swiss_state import swiss_locked

from .common import ChartInputs, jd_of, moment_of

# 60-year cycle; the year begins at the Chaitra new moon and 1987 was Prabhava.
SAMVATSARAS = (
    "Prabhava", "Vibhava", "Sukla", "Pramoda", "Prajapati", "Angirasa", "Srimukha", "Bhava", "Yuva", "Dhatu",
    "Eeswara", "Bahudhanya", "Pramathi", "Vikrama", "Vrisha", "Chitrabhanu", "Subhanu", "Tarana", "Parthiva",
    "Vyaya", "Sarva-jit", "Sarva-dhari", "Virodhi", "Vikriti", "Khara", "Nandana", "Vijaya", "Jaya", "Manmatha",
    "Durmukhi", "Hevilambi", "Vilamba", "Vikari", "Sarvari", "Plava", "Subhakrit", "Sobhakrit", "Krodhi",
    "Viswavasu", "Parabhava", "Plavanga", "Keelaka", "Saumya", "Sadharana", "Virodhikrit", "Paridhavi",
    "Pramadicha", "Ananda", "Rakshasa", "Nala", "Pingala", "Kalayukti", "Siddharthi", "Raudri", "Durmati",
    "Dundubhi", "Rudhirodgari", "Raktakshi", "Krodhana", "Akshaya",
)
# Amanta months, Chaitra first; how a month gets its name depends on the JHora install
# (_month_index).
MONTHS = ("Chaitra", "Vaisakha", "Jyeshtha", "Ashadha", "Sravana", "Bhadrapada", "Aswayuja", "Karthika",
          "Margasira", "Pushya", "Magha", "Phalguna")
TITHIS = ("Pratipat", "Dwitiya", "Tritiya", "Chaturthi", "Panchami", "Shashthi", "Sapthami", "Ashtami",
          "Navami", "Dasami", "Ekadasi", "Dwadasi", "Trayodasi", "Chaturdasi")
NAKSHATRAS = ("Aswini", "Bharani", "Krittika", "Rohini", "Mrigasira", "Aardra", "Punarvasu", "Pushyami",
              "Aasresha", "Makha", "Poorva Phalguni", "Uttara Phalguni", "Hasta", "Chitra", "Swaati", "Visakha",
              "Anuradha", "Jyeshtha", "Moola", "Poorvashadha", "Uttarashadha", "Sravanam", "Dhanishtha",
              "Satabhishak", "Poorvabhadra", "Uttarabhadra", "Revati")
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
DAY_LORDS = ("moon", "mars", "mercury", "jupiter", "venus", "saturn", "sun")
HORA_ORDER = ("sun", "venus", "mercury", "moon", "saturn", "jupiter", "mars")
YOGAS = ("Vishkambha", "Preeti", "Ayushman", "Saubhagya", "Sobhana", "Atiganda", "Sukarma", "Dhriti", "Soola",
         "Ganda", "Vriddhi", "Dhruva", "Vyaghata", "Harshana", "Vajra", "Siddhi", "Vyatipata", "Variyan",
         "Parigha", "Siva", "Siddha", "Sadhya", "Subha", "Sukla", "Brahma", "Indra", "Vaidhriti")
MOVABLE_KARANAS = ("Bava", "Balava", "Kaulava", "Taitula", "Garija", "Vanija", "Vishti")

_FLAGS = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_TRUEPOS
_SYNODIC_DEGREES_PER_DAY = 12.19


@swiss_locked
def _sun_moon(jd: float) -> tuple[float, float]:
    swe.set_sid_mode(swe.SIDM_TRUE_CITRA)
    return swe.calc_ut(jd, swe.SUN, _FLAGS)[0][0], swe.calc_ut(jd, swe.MOON, _FLAGS)[0][0]


def _elongation(jd: float) -> float:
    sun, moon = _sun_moon(jd)
    return (moon - sun) % 360


def _new_moon_before(jd: float) -> float:
    """The last new moon at or before a moment."""
    t = jd - _elongation(jd) / _SYNODIC_DEGREES_PER_DAY
    for _ in range(60):
        e = _elongation(t)
        e = e - 360 if e > 180 else e
        t -= e / _SYNODIC_DEGREES_PER_DAY
        if abs(e) < 1e-9:
            break
    return t


def _sun_sign(jd: float) -> int:
    return int(_sun_moon(jd)[0] // 30)


@swiss_locked
def _tropical_sun_sign(jd: float) -> int:
    return int(swe.calc_ut(jd, swe.SUN, swe.FLG_SWIEPH | swe.FLG_TRUEPOS)[0][0] // 30)


def _month_index(new_moon: float, rule: str = "tropical_sun") -> tuple[int, bool]:
    """(name index, adhika) of the lunar month that starts at this new moon. A month in which the
    Sun enters no sidereal sign is Adhika. Its name, by JHora install:
    - "tropical_sun" (first install, 13 exports): the Sun's tropical sign at the new moon.
    - "sidereal_ingress" (second install): the sidereal sign the Sun enters during the month,
      Chaitra holding its entry into Aries; an Adhika month shares the next month's name.
    """
    first, last = _sun_sign(new_moon), _sun_sign(_new_moon_before(new_moon + 35))
    adhika = last == first
    if rule == "tropical_sun":
        return _tropical_sun_sign(new_moon), adhika
    return (last, False) if not adhika else ((first + 1) % 12, True)


def _karana(elongation: float) -> str:
    half = int(elongation // 6)
    if half == 0:
        return "Kimstughna"
    if half >= 57:
        return ("Sakuna", "Chatushpada", "Naga")[half - 57]
    return MOVABLE_KARANAS[(half - 1) % 7]


def birth_panchanga(inputs: ChartInputs) -> dict:
    jd = jd_of(inputs.birth_utc)
    sun, moon = inputs.longitudes["sun"], inputs.longitudes["moon"]
    elongation = (moon - sun) % 360
    tithi = int(elongation // 12)
    nakshatra_span = 360 / 27
    nakshatra = int(moon // nakshatra_span)

    # Lunar month and year. A month with no sidereal solar ingress is Adhika (leap); the
    # month after it, with the same name, is Nija.
    start = _new_moon_before(jd)
    rule = inputs.month_rule
    index, adhika = _month_index(start, rule)
    if adhika:
        month = "Adhika " + MONTHS[index]
    elif _month_index(_new_moon_before(start - 1), rule)[1]:
        month = "Nija " + MONTHS[index]
    else:
        month = MONTHS[index]
    chaitra = start
    while _month_index(chaitra, rule)[0] != 0:
        chaitra = _new_moon_before(chaitra - 1)
    year = SAMVATSARAS[(moment_of(chaitra).astimezone(inputs.timezone).year - 1987) % 60]

    # Weekday and hora run from sunrise; horas are 60 minutes each.
    rise = inputs.sun_rise(jd - 1)
    while (following := inputs.sun_rise(rise + 0.5)) <= jd:
        rise = following
    weekday = int(rise + inputs.birth_utc.astimezone(inputs.timezone).utcoffset().total_seconds() / 86400
                  + 0.5) % 7
    hora_index = int((jd - rise) * 24)
    hora = HORA_ORDER[(HORA_ORDER.index(DAY_LORDS[weekday]) + hora_index) % 7]

    if tithi == 14:
        tithi_name, paksha = "Pournimasya", None
    elif tithi == 29:
        tithi_name, paksha = "Amavasya", None
    else:
        tithi_name, paksha = TITHIS[tithi % 15], ("Sukla" if tithi < 15 else "Krishna")
    return {
        "samvatsara": year,
        "lunar_month": month,
        "paksha": paksha,
        "tithi": {"index": tithi + 1, "name": tithi_name, "left_percent": (12 - elongation % 12) / 12 * 100},
        "nakshatra": {"index": nakshatra + 1, "name": NAKSHATRAS[nakshatra],
                      "left_percent": (nakshatra_span - moon % nakshatra_span) / nakshatra_span * 100},
        "weekday": WEEKDAYS[weekday],
        "yoga": YOGAS[int(((sun + moon) % 360) // nakshatra_span)],
        "karana": _karana(elongation),
        "hora_lord": hora,
    }


def panchanga_line(panchanga: dict) -> dict:
    """The three lines as JHora prints them (for comparison and display)."""
    lunar = " ".join(part for part in (panchanga["samvatsara"], panchanga["lunar_month"], panchanga["paksha"],
                                       panchanga["tithi"]["name"]) if part)
    return {
        "tithi": f"Lunar day: {lunar} ({panchanga['tithi']['left_percent']:.2f}% left)",
        "nakshatra": f"Nakshatra: {panchanga['nakshatra']['name']} ({panchanga['nakshatra']['left_percent']:.2f}% left)",
        "vara_yoga_karana_hora": (f"{panchanga['weekday']}, {panchanga['yoga']} Yoga, {panchanga['karana']} Karana, "
                                  f"{panchanga['hora_lord'].title()} Hora"),
    }
