from twinsky_engine import ephemeris as swe
import datetime
import math
import pytz
from .calculation_profile import (CalculationProfile, LEGACY_VARGA_PROFILES, TRADITIONAL_VARGA_PROFILE, VARGA_PROFILE,
                                  VARGA_PROFILES)
from .astronomy import astronomy_context, localize_birth, julian_day, planetary_positions
from .swiss_state import swiss_locked
from .varga import map_varga
import json

from .constants import (
    EXALTATION,
    MOOLTRIKONA,
    NATURAL_ENEMIES,
    NATURAL_FRIENDS,
    OWN_SIGNS,
    PLANETS,
    SIGN_LORDS,
    ZODIAC_SIGNS,
)
from .nakshatra import get_nakshatra
from .dasha import calculate_dashas
from .dignity import get_compound_relationship, get_dignity, check_combustion, get_digbala
from .yoga import detect_yogas, detect_kaal_sarpa, detect_graha_yuddha, detect_gandanta
from .panchang import calculate_panchang
from .ashtakavarga import calculate_ashtakavarga
from .jaimini import calculate_jaimini_karakas, calculate_arudha_padas, calculate_upapada, calculate_karakamsha
from .shadbala import calculate_shadbala




def _planet_ids(node_type: str):
    """按显式配置选择罗睺交点，避免修改进程级常量。"""
    if node_type not in {"true_node", "mean_node"}:
        raise ValueError(f"未知节点类型：{node_type!r}")
    planet_ids = dict(PLANETS)
    planet_ids["Rahu"] = swe.TRUE_NODE if node_type == "true_node" else swe.MEAN_NODE
    return planet_ids


def get_sign_and_degree(longitude):
    """Converts 360-degree longitude to Zodiac Sign and degree within that sign."""
    longitude = longitude % 360.0
    sign_idx = int(longitude / 30)
    if sign_idx >= 12:
        sign_idx = 11
    degree = longitude % 30
    # 保留完整度数供 JHora 0.01° 回归与偏差报告使用；展示层再自行格式化。
    return ZODIAC_SIGNS[sign_idx], degree, sign_idx


def calculate_navamsha(longitude):
    """Calculates D9 (Navamsha) sign based on absolute longitude."""
    longitude %= 360
    sign_idx = map_varga(int(longitude / 30), longitude % 30, "d9", "harmonic_nine")
    return ZODIAC_SIGNS[sign_idx]


def _part(longitude: float, count: int) -> tuple[int, int]:
    """Natal sign index and zero-based equal part, clamped inside the sign."""
    sign_idx = int(longitude / 30) % 12
    return sign_idx, min(int((longitude % 30) / (30.0 / count)), count - 1)


def _parivritti_even_reversed(longitude: float, count: int) -> str:
    """JHora 8 default for D-2 (Uma-Shambhu), D-3 and D-16: parts run on through the
    zodiac (sign × count + part); in even signs the parts are taken in reverse."""
    sign_idx, part = _part(longitude, count)
    if sign_idx % 2:
        part = count - 1 - part
    return ZODIAC_SIGNS[(sign_idx * count + part) % 12]


def calculate_d2_hora(longitude):
    """D-2 Hora, JHora 8 default (Uma-Shambhu / re-interpreted Parasara hora)."""
    return _parivritti_even_reversed(longitude, 2)


def calculate_dashamsha(longitude):
    """D-10 (5-8), JHora 8 default; see map_varga."""
    longitude %= 360
    d10_idx = map_varga(int(longitude / 30), longitude % 30, "d10", "odd_own_even_fifth_reversed")
    return ZODIAC_SIGNS[d10_idx]


def calculate_d11_rudramsha(longitude: float) -> str:
    """计算 D11 Rudramsha，采用 JHora/P.V.R. 的 traditional anti-zodiacal seed。"""
    sign_idx = int(longitude / 30) % 12
    part = min(int((longitude % 30) / (30.0 / 11.0)), 10)
    return ZODIAC_SIGNS[(12 - sign_idx + part) % 12]

def calculate_d3_drekkana(longitude):
    """D-3 Drekkana, JHora 8 default ("US" label in its exports)."""
    return _parivritti_even_reversed(longitude, 3)

def calculate_d4_chaturthamsha(longitude):
    """Calculates D4 (Chaturthamsha) sign."""
    sign_idx = int(longitude / 30)
    degree = longitude % 30
    part = int(degree / 7.5)
    d4_idx = (sign_idx + (part * 3)) % 12
    return ZODIAC_SIGNS[d4_idx]


def calculate_d5_panchamsha(longitude: float) -> str:
    """计算 D5 Panchamsha，采用 JHora/P.V.R. traditional method。"""
    sign_idx = int(longitude / 30) % 12
    part = min(int((longitude % 30) / 6.0), 4)
    odd_signs = (0, 10, 8, 2, 6)
    even_signs = (1, 5, 11, 9, 7)
    return ZODIAC_SIGNS[(odd_signs if sign_idx % 2 == 0 else even_signs)[part]]


def calculate_d6_shashthamsha(longitude: float) -> str:
    """计算 D6 Shashthamsha；奇数星座从白羊、偶数星座从天秤起算。"""
    sign_idx = int(longitude / 30) % 12
    part = min(int((longitude % 30) / 5.0), 5)
    start_idx = 0 if sign_idx % 2 == 0 else 6
    return ZODIAC_SIGNS[(start_idx + part) % 12]

def calculate_d7_saptamsha(longitude):
    """D-7 (7-1), JHora 8 default: odd signs forward from themselves, even signs
    backward from their 7th."""
    sign_idx, part = _part(longitude, 7)
    if sign_idx % 2 == 0:
        return ZODIAC_SIGNS[(sign_idx + part) % 12]
    return ZODIAC_SIGNS[(sign_idx + 6 - part) % 12]


def calculate_d8_ashtamsha(longitude: float) -> str:
    """计算 D8 Ashtamsha；活动／固定／双体分别从白羊／射手／狮子起算。"""
    sign_idx = int(longitude / 30) % 12
    part = min(int((longitude % 30) / (30.0 / 8.0)), 7)
    starts = (0, 8, 4)
    return ZODIAC_SIGNS[(starts[sign_idx % 3] + part) % 12]

def calculate_d12_dwadashamsha(longitude):
    """Calculates D12 (Dwadashamsha) sign."""
    sign_idx = int(longitude / 30)
    degree = longitude % 30
    part = int(degree / 2.5)
    d12_idx = (sign_idx + part) % 12
    return ZODIAC_SIGNS[d12_idx]


def calculate_d16_shodashamsha(longitude):
    """D-16 (Rev), JHora 8 default."""
    return _parivritti_even_reversed(longitude, 16)


def calculate_d20_vimshamsha(longitude):
    """Calculates D20 (Vimshamsha) sign — Spiritual Progress, Worship.
    20 equal parts of 1.5° each.
    Start sign = (sign_idx * 8) % 12 counted from Aries.
    Validated against VedAstro Vargas.cs VimshamshaTable."""
    sign_idx = int(longitude / 30)
    degree = longitude % 30
    part = int(degree / 1.5)
    if part >= 20:
        part = 19
    start_idx = (sign_idx * 8) % 12
    d20_idx = (start_idx + part) % 12
    return ZODIAC_SIGNS[d20_idx]


def calculate_d27_bhamsha(longitude):
    """Calculates D27 (Bhamsha / Saptavimshamsha) sign — Strength, Courage.
    27 equal parts of ~1.1111° each.
    Fire signs (Aries,Leo,Sag) start from Aries.
    Earth signs (Taurus,Virgo,Cap) start from Cancer.
    Air signs (Gemini,Libra,Aqua) start from Libra.
    Water signs (Cancer,Scorpio,Pisces) start from Capricorn.
    Validated against VedAstro Vargas.cs BhamshaTable."""
    sign_idx = int(longitude / 30)
    degree = longitude % 30
    part = int(degree / (30.0 / 27.0))
    if part >= 27:
        part = 26
    # Determine element of the sign (0=Fire, 1=Earth, 2=Air, 3=Water)
    element = sign_idx % 4
    if element == 0:    # Fire signs: Aries(0), Leo(4), Sagittarius(8)
        start_idx = 0   # Aries
    elif element == 1:  # Earth signs: Taurus(1), Virgo(5), Capricorn(9)
        start_idx = 3   # Cancer
    elif element == 2:  # Air signs: Gemini(2), Libra(6), Aquarius(10)
        start_idx = 6   # Libra
    else:               # Water signs: Cancer(3), Scorpio(7), Pisces(11)
        start_idx = 9   # Capricorn
    d27_idx = (start_idx + part) % 12
    return ZODIAC_SIGNS[d27_idx]

def calculate_d24_chaturvimshamsha(longitude):
    """D-24 (Rev), JHora 8 default: odd signs forward from Leo, even signs backward
    from Cancer."""
    sign_idx, part = _part(longitude, 24)
    if sign_idx % 2 == 0:
        return ZODIAC_SIGNS[(4 + part) % 12]
    return ZODIAC_SIGNS[(3 - part) % 12]

def calculate_d30_trimshamsha(longitude: float) -> str:
    """Calculates D30 (Trimshamsha) sign — Misfortunes & Diseases.
    Uses the BPHS unequal division: 5°, 5°, 8°, 7°, 5° for odd signs
    and reversed for even signs."""
    sign_idx = int(longitude / 30)
    degree = longitude % 30
    is_odd = (sign_idx + 1) % 2 != 0

    if is_odd:
        # 奇数星座：白羊、水瓶、射手、双子、天秤。
        divisions = ((5, 0), (10, 10), (18, 8), (25, 2), (30, 6))
    else:
        # 偶数星座：金牛、处女、双鱼、摩羯、天蝎。
        divisions = ((5, 1), (12, 5), (20, 11), (25, 9), (30, 7))
    return ZODIAC_SIGNS[next(rasi for upper, rasi in divisions if degree < upper)]

def calculate_d60_shashtiamsha(longitude: float) -> str:
    """D-60 (RvAr), JHora 8 default: odd signs forward from Aries, even signs backward
    from Pisces."""
    sign_idx, part = _part(longitude, 60)
    if sign_idx % 2 == 0:
        return ZODIAC_SIGNS[part % 12]
    return ZODIAC_SIGNS[(11 - part) % 12]


def calculate_d40_khavedamsha(longitude):
    """Calculates D40 (Khavedamsha / Akshavedamsha) sign — Auspicious/Inauspicious effects.
    40 equal parts of 0.75° each.
    Odd signs start from Aries, Even signs start from Libra.
    Per K.S. Charak / VedAstro Vargas.cs AkshavedamshaTable."""
    sign_idx = int(longitude / 30)
    degree = longitude % 30
    part = int(degree / 0.75)
    if part >= 40:
        part = 39
    if (sign_idx + 1) % 2 != 0:  # Odd sign
        start_idx = 0   # Aries
    else:                         # Even sign
        start_idx = 6   # Libra
    d40_idx = (start_idx + part) % 12
    return ZODIAC_SIGNS[d40_idx]


def calculate_d45_akshavedamsha(longitude: float) -> str:
    """计算经典 D45；活动／固定／双体分别从白羊／狮子／射手起算。"""
    sign_idx = int(longitude / 30) % 12
    part = min(int((longitude % 30) / (30.0 / 45.0)), 44)
    starts = (0, 4, 8)
    return ZODIAC_SIGNS[(starts[sign_idx % 3] + part) % 12]


def calculate_varga_signs(longitude: float, profile: str = VARGA_PROFILE) -> dict[str, str]:
    """一次计算本项目开放的 19 张分盘星座；档案不匹配时明确拒绝。"""
    if profile in LEGACY_VARGA_PROFILES:
        profile = VARGA_PROFILE
    if profile not in VARGA_PROFILES:
        raise ValueError(f"未知分盘公式档案：{profile!r}")
    calculators = {
        "d2_sign": calculate_d2_hora,
        "d3_sign": calculate_d3_drekkana,
        "d4_sign": calculate_d4_chaturthamsha,
        "d5_sign": calculate_d5_panchamsha,
        "d6_sign": calculate_d6_shashthamsha,
        "d7_sign": calculate_d7_saptamsha,
        "d8_sign": calculate_d8_ashtamsha,
        "d9_sign": calculate_navamsha,
        "d10_sign": calculate_dashamsha,
        "d11_sign": calculate_d11_rudramsha,
        "d12_sign": calculate_d12_dwadashamsha,
        "d16_sign": calculate_d16_shodashamsha,
        "d20_sign": calculate_d20_vimshamsha,
        "d24_sign": calculate_d24_chaturvimshamsha,
        "d27_sign": calculate_d27_bhamsha,
        "d30_sign": calculate_d30_trimshamsha,
        "d40_sign": calculate_d40_khavedamsha,
        "d45_sign": calculate_d45_akshavedamsha,
        "d60_sign": calculate_d60_shashtiamsha,
    }
    signs = {key: calculator(longitude) for key, calculator in calculators.items()}
    if profile == TRADITIONAL_VARGA_PROFILE:
        signs.update(_traditional_varga_signs(longitude))
    return signs


def _traditional_varga_signs(longitude: float) -> dict[str, str]:
    """JHora's "Trd" variants: Parasara D-3 (1st/5th/9th), D-7 (even signs from the 7th, forward),
    D-10 (even signs from the 9th), D-16 (movable/fixed/dual from Aries/Leo/Sagittarius),
    D-24 (odd from Leo, even from Cancer, forward) and D-60 (from the sign itself)."""
    sign, degree = int(longitude // 30) % 12, longitude % 30
    odd = sign % 2 == 0

    def part(count):
        return min(int(degree / (30.0 / count)), count - 1)
    indices = {
        "d3_sign": sign + 4 * part(3),
        "d7_sign": sign + part(7) + (0 if odd else 6),
        "d10_sign": sign + part(10) + (0 if odd else 8),
        "d16_sign": (0, 4, 8)[sign % 3] + part(16),
        "d24_sign": (4 if odd else 3) + part(24),
        "d60_sign": sign + part(60),
    }
    return {key: ZODIAC_SIGNS[index % 12] for key, index in indices.items()}

def get_vedic_aspects(planet_name, sign_idx):
    """
    Calculates the signs aspected by a planet based on BPHS rules.
    Standard Parashari: only Mars, Jupiter, Saturn have special aspects.
    Rahu/Ketu get only the universal 7th aspect.
    """
    aspected_indices = [(sign_idx + 6) % 12]

    if planet_name == "Mars":
        aspected_indices.extend([(sign_idx + 3) % 12, (sign_idx + 7) % 12])
    elif planet_name == "Jupiter":
        aspected_indices.extend([(sign_idx + 4) % 12, (sign_idx + 8) % 12])
    elif planet_name == "Saturn":
        aspected_indices.extend([(sign_idx + 2) % 12, (sign_idx + 9) % 12])

    return [ZODIAC_SIGNS[idx] for idx in sorted(set(aspected_indices))]


def _house_from_lagna(planet_sign_idx, lagna_sign_idx):
    """Whole-sign house number (1-12) from the Ascendant sign."""
    return ((planet_sign_idx - lagna_sign_idx) % 12) + 1


def _to_jd(dob_str, time_str, timezone_str):
    """Convert local date/time to Julian Day and return (jd, birth_dt_local)."""
    local_dt = localize_birth(dob_str, time_str, timezone_str)
    return julian_day(local_dt), local_dt


def calculate_bhava_chalit(asc_lon, raw_planets):
    """
    Calculate Bhava Chalit (Equal House from Lagna midpoint).

    In Bhava Chalit, house cusps are at 15° before and after the Lagna degree.
    Bhava 1 midpoint = Lagna. Cusp 1 starts at (Lagna - 15°).
    Each house spans exactly 30°.

    A planet's Bhava house may differ from its Rashi (whole-sign) house
    when it's near a sign boundary.

    Returns
    -------
    dict: {planet_name: {"bhava_house": int, "rashi_house": int, "shifted": bool}}
    """
    # Bhava 1 midpoint is at the Lagna degree
    # Cusp of house 1 starts at asc_lon - 15°
    cusp_start = (asc_lon - 15.0) % 360.0

    asc_sign_idx = int(asc_lon / 30) % 12

    result = {}
    for name, rp in raw_planets.items():
        planet_lon = rp["lon"]

        # Rashi house (whole-sign)
        rashi_house = ((rp["sign_idx"] - asc_sign_idx) % 12) + 1

        # Bhava house (equal house from lagna midpoint)
        diff = (planet_lon - cusp_start) % 360.0
        bhava_house = int(diff / 30.0) + 1
        if bhava_house > 12:
            bhava_house = 12

        result[name] = {
            "bhava_house": bhava_house,
            "rashi_house": rashi_house,
            "shifted": bhava_house != rashi_house,
        }

    return result


_PLANET_SERIAL = {
    "Sun": 1,
    "Moon": 2,
    "Mars": 3,
    "Mercury": 4,
    "Jupiter": 5,
    "Venus": 6,
    "Saturn": 7,
    "Rahu": 8,
    "Ketu": 9,
}
# Spelled as JHora 8 prints them.
_SHAYANADI = (
    "Sayana",
    "Upavesana",
    "Netrapani",
    "Prakasana",
    "Gamana",
    "Aagamana",
    "Sabha",
    "Aagama",
    "Bhojana",
    "NrityaLipsa",
    "Kautuka",
    "Nidra",
)
_MALEFICS = frozenset({"Sun", "Mars", "Saturn", "Rahu", "Ketu"})
# JHora 8 avasthas treat the nodes' own signs, exaltation and natural friendships
# like this (the same for Rahu and Ketu); fitted on 13 exports.
_NODE_OWN = {"Rahu": ("Aquarius", "Virgo"), "Ketu": ("Scorpio", "Pisces")}
_NODE_EXALTATION = {"Rahu": "Taurus", "Ketu": "Scorpio"}
_NODE_FRIENDS = ("Venus", "Saturn")
_NODE_ENEMIES = ("Sun", "Moon", "Mars")


def _is_own(planet_name: str, sign: str) -> bool:
    if planet_name in _NODE_OWN:
        return sign in _NODE_OWN[planet_name]
    return sign in OWN_SIGNS.get(planet_name, ())


def _is_exalted(planet_name: str, sign: str) -> bool:
    if planet_name in _NODE_EXALTATION:
        return _NODE_EXALTATION[planet_name] == sign
    return EXALTATION.get(planet_name, (None,))[0] == sign


def _natural_relationship(planet_name: str, sign: str) -> str:
    """按星座主星返回天然关系，仅供 Avastha 使用。"""
    sign_lord = SIGN_LORDS[sign]
    friends = _NODE_FRIENDS if planet_name in _NODE_OWN else NATURAL_FRIENDS.get(planet_name, ())
    enemies = _NODE_ENEMIES if planet_name in _NODE_OWN else NATURAL_ENEMIES.get(planet_name, ())
    if sign_lord in friends:
        return "friend"
    if sign_lord in enemies:
        return "enemy"
    return "neutral"


def _node_compound_relationship(planet_name: str, sign: str, planet_signs: dict) -> str:
    """Natural plus temporal relationship of a node to its sign lord."""
    lord = SIGN_LORDS[sign]
    natural = {"friend": 1, "neutral": 0, "enemy": -1}[_natural_relationship(planet_name, sign)]
    distance = (planet_signs[lord] - planet_signs[planet_name]) % 12 + 1
    temporal = 1 if distance in (2, 3, 4, 10, 11, 12) else -1
    return {2: "great_friend", 1: "friend", 0: "neutral", -1: "enemy", -2: "great_enemy"}[natural + temporal]


def _jagratadi(planet_name: str, planet_data: dict) -> str:
    """计算 BPHS 的醒／梦／眠状态。"""
    sign = str(planet_data["sign"])
    dignity = str(planet_data.get("dignity", "neutral"))
    if planet_name in _NODE_OWN:
        awake = _is_own(planet_name, sign) or _is_exalted(planet_name, sign)
    else:
        awake = dignity in {"exalted", "mooltrikona", "own_sign"}
    if awake:
        return "Jaagrita"
    if _natural_relationship(planet_name, sign) == "enemy":
        return "Sushupta"
    return "Swapna"


def _angular_distance(first: float, second: float) -> float:
    """返回两黄经的最小夹角。"""
    distance = abs(first - second) % 360.0
    return min(distance, 360.0 - distance)


def _mood(planet_name: str, planet_data: dict, raw_planets: dict, asc_sign_idx: int | None = None) -> list[str]:
    """计算 JHora ``Mood (D-1)`` 所并列的状态。

    Mood 不是单选尊贵度：JHora 同时列出 Deeptadi 与 Lajjitadi（Lajjita、Garvita）。
    规则由 13 份 JHora 导出的九曜逐项回归固定。
    """
    sign = str(planet_data["sign"])
    sign_lord = SIGN_LORDS[sign]
    is_exalted = _is_exalted(planet_name, sign)
    is_own = _is_own(planet_name, sign)
    is_mooltrikona_sign = MOOLTRIKONA.get(planet_name, (None,))[0] == sign
    planet_signs = {
        name: int(raw["sign_idx"])
        for name, raw in raw_planets.items()
    }
    sign_idx = planet_signs[planet_name]
    states: list[str] = []

    if is_exalted:
        states.append("Deepta")
    if is_own:
        states.append("Swastha")
    if sign_lord != planet_name:
        if planet_name in _NODE_OWN:
            relationship = _node_compound_relationship(planet_name, sign, planet_signs)
        else:
            relationship = get_compound_relationship(planet_name, sign, planet_signs)
        states.append({
            "great_friend": "Mudita",
            "friend": "Saanta",
            "neutral": "Deena",
            "enemy": "Duhkhita",
            "great_enemy": "Duhkhita",
        }[relationship])

    # Vikala: sharing the sign with at least two other natural malefics.
    malefic_mates = [name for name in _MALEFICS if name != planet_name and planet_signs.get(name) == sign_idx]
    if len(malefic_mates) >= 2:
        states.append("Vikala")

    if sign_lord in _MALEFICS:
        states.append("Khala")
    if (
        planet_name != "Sun"
        and _angular_distance(
            float(raw_planets[planet_name]["lon"]),
            float(raw_planets["Sun"]["lon"]),
        ) <= 6.0
    ):
        states.append("Kopita")
    # Lajjita: in the 5th house together with a malefic.
    if asc_sign_idx is not None and (sign_idx - asc_sign_idx) % 12 == 4 and malefic_mates:
        states.append("Lajjita")
    if is_exalted or is_mooltrikona_sign:
        states.append("Garvita")
    return list(dict.fromkeys(states))


@swiss_locked
def _ghati_since_sunrise(jd: float, lat: float, lon: float) -> int:
    """返回出生时自最近日出起算的整数 ghati（向上取整）。"""
    rise_flags = swe.FLG_SWIEPH | swe.FLG_TRUEPOS
    # JHora/P.V.R. 的 Ishta Ghati 使用印度日出口径：太阳圆心过地平、
    # 不计大气折射。普通天文日出会使 Shayanadi 整体偏一格。
    rise_mode = swe.CALC_RISE | swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION
    _, rise = swe.rise_trans(
        jd - 1.0,
        swe.SUN,
        rise_mode,
        (lon, lat, 0.0),
        flags=rise_flags,
    )
    sunrise_jd = float(rise[0])
    if sunrise_jd > jd:
        _, rise = swe.rise_trans(
            jd - 2.0,
            swe.SUN,
            rise_mode,
            (lon, lat, 0.0),
            flags=rise_flags,
        )
        sunrise_jd = float(rise[0])
    return math.ceil((jd - sunrise_jd) * 60.0)


def _shayanadi(
    planet_name: str,
    raw_planets: dict,
    asc_sign_idx: int,
    ghati: int,
) -> str:
    """以出生星宿、九分段、ghati 与上升计算 Shayanadi。"""
    raw = raw_planets[planet_name]
    nakshatra = int(float(raw["lon"]) / (360.0 / 27.0)) + 1
    birth_nakshatra = int(float(raw_planets["Moon"]["lon"]) / (360.0 / 27.0)) + 1
    navamsha_part = min(int(float(raw["degree"]) / (30.0 / 9.0)) + 1, 9)
    total = (
        nakshatra * _PLANET_SERIAL[planet_name] * navamsha_part
        + birth_nakshatra
        + ghati
        + asc_sign_idx
        + 1
    )
    return _SHAYANADI[(total - 1) % 12]


def calculate_avasthas(
    planets_data: dict,
    raw_planets: dict,
    *,
    jd: float | None = None,
    lat: float | None = None,
    lon: float | None = None,
    asc_sign_idx: int | None = None,
) -> dict:
    """
    Calculate Planetary Avasthas (age states) per BPHS.

    Five states based on degree in sign:
    - Baala (Infant): 0-6° — weak, dependent, immature results
    - Kumara (Adolescent): 6-12° — growing, partially effective
    - Yuva (Youth): 12-18° — full strength, best results
    - Vriddha (Old): 18-24° — declining, delayed results
    - Mrita (Dead): 24-30° — very weak, negligible results

    Returns
    -------
    dict: {planet_name: {"avastha": str, "degree": float, "strength_factor": float, "description": str}}
    """
    AVASTHA_TABLE = [
        ("Baala", 0, 6, 0.25, "Infant state — immature, dependent, weak delivery of results."),
        ("Kumara", 6, 12, 0.50, "Adolescent state — growing potential, partially effective."),
        ("Yuva", 12, 18, 1.00, "Youth state — full vigor, maximum capacity to deliver results."),
        ("Vriddha", 18, 24, 0.50, "Old state — declining energy, delayed or reduced results."),
        ("Mrita", 24, 30, 0.125, "Dead state — exhausted, negligible capacity to deliver results."),
    ]

    # For odd signs: Bala→Kumara→Yuva→Vriddha→Mrita (normal order)
    # For even signs: Mrita→Vriddha→Yuva→Kumara→Bala (reverse order)
    # BPHS 的偶数星座规则需镜像度数；只反转表行会保留原区间，
    # 实际上不会改变任何结果。

    result = {}
    for name, rp in raw_planets.items():
        degree = rp["degree"]
        sign_idx = rp["sign_idx"]
        is_odd_sign = (sign_idx % 2) == 0  # Aries=0 (odd), Taurus=1 (even), etc.

        effective_degree = degree if is_odd_sign else 30.0 - degree

        avastha_name = "Yuva"
        strength_factor = 1.0
        description = ""

        for avastha, start, end, factor, desc in AVASTHA_TABLE:
            if start <= effective_degree < end or (
                end == 30 and effective_degree >= 24
            ):
                avastha_name = avastha
                strength_factor = factor
                description = desc
                break

        enriched = planets_data.get(name)
        mood = _mood(name, enriched, raw_planets, asc_sign_idx) if enriched else []
        result[name] = {
            "avastha": avastha_name,
            "baladi": avastha_name,
            "degree": round(degree, 2),
            "strength_factor": strength_factor,
            "description": description,
            "jagratadi": _jagratadi(name, enriched) if enriched else None,
            "deeptadi": [state for state in mood if state != "Garvita"],
            "mood": mood,
            "shayanadi": None,
            "jhora_alignment": {
                "baladi": True,
                "jagratadi": enriched is not None,
                "deeptadi": enriched is not None,
                "mood": enriched is not None,
                "shayanadi": False,
            },
        }

    if (
        jd is not None
        and lat is not None
        and lon is not None
        and asc_sign_idx is not None
        and "Moon" in raw_planets
    ):
        ghati = _ghati_since_sunrise(jd, lat, lon)
        for name, metrics in result.items():
            metrics["shayanadi"] = _shayanadi(name, raw_planets, asc_sign_idx, ghati)
            metrics["jhora_alignment"]["shayanadi"] = True

    return result


@swiss_locked
def calculate_vedic_chart(dob_str: str, time_str: str, lat: float, lon: float, timezone_str: str,
                          query_date_str: str = None, ephe_path: str = '',
                          node_type: str = "true_node", karaka_scheme: str = "eight",
                          varga_profile: str = VARGA_PROFILE, local_datetime=None,
                          birth_precision: str | None = None, require_swiss_ephemeris: bool = True):
    """
    Calculates a chart using TwinSky's canonical sidereal True Citra profile.

    Parameters
    ----------
    dob_str : str  "YYYY-MM-DD"
    time_str : str "HH:MM" (24-hour format)
    lat : float    Latitude (e.g., 28.6139 for Delhi)
    lon : float    Longitude (e.g., 77.2090 for Delhi)
    timezone_str : str  (e.g., "Asia/Kolkata")
    query_date_str : str, optional  "YYYY-MM-DD" for Dasha lookup. Defaults to today.
    ephe_path : str, optional  Path to Swiss Ephemeris data files. Defaults to '' (bundled).

    Returns
    -------
    dict: Full chart data including planets, nakshatra, dasha, yogas, panchang.
    """
    profile = CalculationProfile(node_type, karaka_scheme, varga_profile)
    local_dt = localize_birth(dob_str, time_str, timezone_str, local_datetime)
    birth_precision = birth_precision or ("SECOND" if time_str.count(":") == 2 else "MINUTE")
    context = astronomy_context(local_dt, lat, lon, timezone_str, profile, ephe_path,
                                birth_precision, require_swiss_ephemeris)
    jd = context.julian_day_ut
    flags = context.requested_flags
    ayanamsha_val = context.ayanamsa_unrounded
    asc_lon = context.ascendant_longitude
    asc_sign, asc_deg, asc_sign_idx = get_sign_and_degree(asc_lon)
    asc_nak = get_nakshatra(asc_lon)

    # --- Planetary positions ---
    raw_planets = {}
    atomic_grahas = {p.planet: p for p in context.grahas}
    sun_lon = None
    actual_planet_flags = {}

    for position in context.grahas:
        name = position.planet
        if position.derived_from is None:
            actual_planet_flags[name] = position.effective_flags
        planet_lon = position.sidereal_longitude
        speed = position.longitude_speed
        sign, deg, sign_idx = position.sign, position.sign_degree, ZODIAC_SIGNS.index(position.sign)

        if name in ("Rahu", "Ketu"):
            is_retrograde = True
        elif name in ("Sun", "Moon"):
            is_retrograde = False
        else:
            is_retrograde = speed < 0

        if name == "Sun":
            sun_lon = planet_lon

        raw_planets[name] = {
            "lon": planet_lon,
            "sign": sign,
            "degree": deg,
            "sign_idx": sign_idx,
            "speed": speed,
            "is_retrograde": is_retrograde,
        }

    # --- Build enriched planet data ---
    planets_output = {}
    planets_for_yoga = {}
    planets_in_signs = {name: rp["sign_idx"] for name, rp in raw_planets.items()}

    for name, rp in raw_planets.items():
        house = _house_from_lagna(rp["sign_idx"], asc_sign_idx)
        position = atomic_grahas[name]
        dignity = get_dignity(name, rp["sign"], rp["degree"], planets_in_signs)
        is_combust = check_combustion(name, rp["lon"], sun_lon, rp["is_retrograde"]) if sun_lon is not None else False
        has_digbala = get_digbala(name, house)

        planet_entry = {
            "sign": rp["sign"],
            "degree": rp["degree"],
            "house": house,
            "nakshatra": position.nakshatra,
            "pada": position.pada,
            "nakshatra_lord": position.nakshatra_lord,
            "is_retrograde": rp["is_retrograde"],
            "is_combust": is_combust,
            "dignity": dignity,
            "has_digbala": has_digbala,
            **calculate_varga_signs(rp["lon"], varga_profile),
            "aspects": get_vedic_aspects(name, rp["sign_idx"]),
        }
        planets_output[name] = planet_entry
        planets_for_yoga[name] = {
            "sign": rp["sign"],
            "sign_idx": rp["sign_idx"],
            "house": house,
            "dignity": dignity,
            "is_combust": is_combust,
        }

    # --- Dasha ---
    moon_lon = raw_planets["Moon"]["lon"]

    query_dt = datetime.datetime.now(pytz.timezone(timezone_str))
    if query_date_str:
        query_dt = datetime.datetime.strptime(query_date_str, "%Y-%m-%d")
    dasha_data = calculate_dashas(moon_lon, context.birth_utc_datetime, query_dt,
                                  calculation_profile=profile.to_dict(), timezone_id=timezone_str,
                                  canonical_moon=atomic_grahas["Moon"])

    # --- Yogas ---
    yogas = detect_yogas(planets_for_yoga, asc_sign)

    # --- Panchang ---
    panchang_data = calculate_panchang(jd, sun_lon, moon_lon, lat, lon)

    # --- Ashtakavarga ---
    sav_planets = {name: rp["sign_idx"] for name, rp in raw_planets.items() if name in ["Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"]}
    ashtakavarga_data = calculate_ashtakavarga(sav_planets, asc_sign_idx)

    # --- Assemble output ---
    jaimini_karakas = calculate_jaimini_karakas(planets_output, scheme=karaka_scheme)
    profile_snapshot = profile.to_dict()

    chart_data = {
        "division": "d1", "method_id": "sidereal_rasi", "formula_version": "1.0.0",
        "metadata": {
            "dob": dob_str,
            "time": time_str,
            "coordinates": {"lat": lat, "lon": lon},
            "timezone": timezone_str,
            "ayanamsha": "True Citra",
            "node_type": node_type,
            "karaka_scheme": karaka_scheme,
            "varga_profile": varga_profile,
            "ayanamsha_degrees": round(ayanamsha_val, 4),
            "query_date": query_dt.strftime("%Y-%m-%d"),
            "calculation_profile": profile_snapshot,
            "astronomy_context": context.to_dict(),
            "calculation_metadata": {
                "calculation_profile_id": profile_snapshot["profile_id"],
                "formula_version": "natal-envelope-1.0.0",
                "local_datetime": local_dt.isoformat(),
                "timezone": timezone_str,
                "resolved_utc_offset_seconds": local_dt.utcoffset().total_seconds(),
                "utc_datetime": local_dt.astimezone(pytz.utc).isoformat(),
                "julian_day_ut": jd,
                "coordinates": {"lat": lat, "lon": lon},
                "ayanamsa_degrees": ayanamsha_val,
                "ayanamsa_function": "swe.get_ayanamsa_ut",
                "requested_planet_flags": int(flags),
                "returned_planet_flags": actual_planet_flags,
                "ephemeris_path": ephe_path,
            },
        },
        "panchang": panchang_data,
        "lagna": {
            "sign": asc_sign,
            "degree": asc_deg,
            "nakshatra": asc_nak["name"],
            "pada": asc_nak["pada"],
            **calculate_varga_signs(asc_lon, varga_profile),
        },
        "planets": planets_output,
        "dashas": dasha_data,
        "yogas": yogas,
        "ashtakavarga": ashtakavarga_data,
        "jaimini_karakas": jaimini_karakas,
        "shadbala": calculate_shadbala(planets_output, raw_planets, is_day_birth=((asc_lon - sun_lon + 360) % 360) < 180),
        "bhava_chalit": calculate_bhava_chalit(asc_lon, raw_planets),
        "avasthas": calculate_avasthas(
            planets_output,
            raw_planets,
            jd=jd,
            lat=lat,
            lon=lon,
            asc_sign_idx=asc_sign_idx,
        ),
        "kaal_sarpa": detect_kaal_sarpa(raw_planets),
        "graha_yuddha": detect_graha_yuddha(raw_planets),
        "gandanta": detect_gandanta(raw_planets, asc_lon),
        "arudha_padas": calculate_arudha_padas(asc_sign, planets_output),
        "upapada": calculate_upapada(asc_sign, planets_output),
        "karakamsha": calculate_karakamsha(jaimini_karakas, planets_output, asc_sign),
    }

    return chart_data


@swiss_locked
def calculate_transit(transit_date_str: str, natal_chart: dict, timezone_str: str = "Asia/Kolkata"):
    """
    Calculate current planetary transit positions and overlay on natal chart.

    Parameters
    ----------
    transit_date_str : str  "YYYY-MM-DD"
    natal_chart : dict  Output from calculate_vedic_chart()
    timezone_str : str

    Returns
    -------
    dict with transit planets, house placements from natal Lagna/Moon, and Sade Sati status.
    """
    # 与本命盘保持同一 True Citra 参数，避免 transit 出现系统性偏差。
    metadata = natal_chart["metadata"]
    profile = CalculationProfile(metadata.get("node_type", "true_node"),
                                 metadata.get("karaka_scheme", "eight"),
                                 metadata.get("varga_profile", VARGA_PROFILE))
    ephe_path = metadata.get("calculation_metadata", {}).get("ephemeris_path", "")

    # Transit at noon on the given date
    dt = datetime.datetime.strptime(transit_date_str, "%Y-%m-%d")
    local_tz = pytz.timezone(timezone_str)
    local_noon = local_tz.localize(dt.replace(hour=12))
    jd = julian_day(local_noon)
    positions = planetary_positions(jd, profile, ephe_path)

    natal_lagna_sign = natal_chart["lagna"]["sign"]
    natal_lagna_idx = ZODIAC_SIGNS.index(natal_lagna_sign)

    natal_moon_sign = natal_chart["planets"]["Moon"]["sign"]
    natal_moon_idx = ZODIAC_SIGNS.index(natal_moon_sign)

    transit_planets = {}
    transit_sun_lon = None

    for position in positions:
        name = position.planet
        planet_lon = position.sidereal_longitude
        speed = position.longitude_speed
        sign, deg, sign_idx = position.sign, position.sign_degree, ZODIAC_SIGNS.index(position.sign)

        if name in ("Rahu", "Ketu"):
            is_retro = True
        elif name in ("Sun", "Moon"):
            is_retro = False
        else:
            is_retro = speed < 0

        if name == "Sun":
            transit_sun_lon = planet_lon

        house_from_lagna = _house_from_lagna(sign_idx, natal_lagna_idx)
        house_from_moon = _house_from_lagna(sign_idx, natal_moon_idx)

        transit_planets[name] = {
            "sign": sign,
            "degree": deg,
            "is_retrograde": is_retro,
            "nakshatra": position.nakshatra,
            "house_from_lagna": house_from_lagna,
            "house_from_moon": house_from_moon,
            "sav_points": natal_chart.get("ashtakavarga", {}).get("sarvashtakavarga", {}).get(sign, 0)
        }

    # --- Sade Sati detection ---
    saturn_sign_idx = ZODIAC_SIGNS.index(transit_planets["Saturn"]["sign"])
    sade_sati_active = False
    sade_sati_phase = None
    dist = (saturn_sign_idx - natal_moon_idx) % 12
    if dist == 11:
        sade_sati_active = True
        sade_sati_phase = "rising (12th from Moon)"
    elif dist == 0:
        sade_sati_active = True
        sade_sati_phase = "peak (over Moon)"
    elif dist == 1:
        sade_sati_active = True
        sade_sati_phase = "setting (2nd from Moon)"

    # --- Rahu-Ketu transit axis ---
    rahu_house_lagna = transit_planets["Rahu"]["house_from_lagna"]
    ketu_house_lagna = transit_planets["Ketu"]["house_from_lagna"]

    return {
        "transit_date": transit_date_str,
        "effective_flags": {p.planet: p.effective_flags for p in positions},
        "planets": transit_planets,
        "sade_sati": {
            "active": sade_sati_active,
            "phase": sade_sati_phase,
            "saturn_transit_sign": transit_planets["Saturn"]["sign"],
            "natal_moon_sign": natal_moon_sign,
        },
        "rahu_ketu_axis": {
            "rahu_house_from_lagna": rahu_house_lagna,
            "ketu_house_from_lagna": ketu_house_lagna,
            "rahu_sign": transit_planets["Rahu"]["sign"],
            "ketu_sign": transit_planets["Ketu"]["sign"],
        },
    }


if __name__ == "__main__":
    data = calculate_vedic_chart(
        dob_str="1990-04-15",
        time_str="14:30",
        lat=28.6139,
        lon=77.2090,
        timezone_str="Asia/Kolkata"
    )
    print("=== NATAL CHART ===")
    print(json.dumps(data, indent=2))

    print("\n=== TRANSIT ===")
    transit = calculate_transit("2026-02-28", data)
    print(json.dumps(transit, indent=2))
