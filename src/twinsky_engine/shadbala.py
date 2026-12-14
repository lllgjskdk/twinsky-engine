"""Pure, opt-in classical sixfold strength. No Swiss calls or legacy fallback.

See docs/research/shadbala_phase4_sources.md for deliberately named conventions.
Missing/ambiguous inputs propagate as null; capability is a separate report.
"""
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import date
from hashlib import sha256
import json
from math import isfinite

from .ids import RASIS
from twinsky_engine._vendor.dashaflow.constants import NATURAL_ENEMIES, NATURAL_FRIENDS, SIGN_LORDS

METHOD_ID = "twinsky_classical_sixfold_v1"
FORMULA_VERSION = "1.0.0"
# Names the EXISTING arithmetic, not a newly validated astronomical provider.
CHESHTA_METHOD_ID = "raman_105_107_shortest_midpoint_v1"
DRIG_METHOD_ID = "raman_110_120_directed_aspects_signed_quarter_v1"
# BPHS 26.9-12, Santhanam translation pp255-256; not a JHora provider.
# The online transcription's Jupiter +45 is corroborated by the printed
# translation. The older research PDF says +15; do not silently merge editions.
BPHS26_ASPECT_METHOD_ID = "bphs26_santhanam_special_aspects_v1"
PARASARA_REFERENCE_DRIG_METHOD_ID = "jhora8_parasara_quantified_graha_drishti_v1"
# The BPHS kernel above, except Jupiter's 5th/9th aspects fall linearly from 60 to
# the ordinary value at the end of the house (60-2d, 60-1.5d), like Mars and Saturn.
# Matches every Drik value JHora 8 printed (21 planets, 156 houses).
JHORA8_ASPECT_METHOD_ID = "jhora8_graha_drishti_v1"
CLASSICAL = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")
MOVING = tuple(p for p in CLASSICAL if p not in {"sun", "moon"})
VARGAS = ("d1", "d2", "d3", "d7", "d9", "d12", "d30")
SIX = ("sthana", "dig", "kala", "cheshta", "naisargika", "drik")
KALA = ("nathonnata", "paksha", "tribhaga", "abda", "masa", "vara", "hora", "ayana", "yuddha")
STHANA = ("uchcha", "saptavargaja", "ojayugma", "kendra", "drekkana")
REQUIRED_RUPAS = dict(zip(CLASSICAL, (6.5, 6, 5, 7, 6.5, 5.5, 5)))
DEBILITATION = dict(zip(CLASSICAL, (190, 213, 118, 345, 275, 177, 20)))
# BPHS 3.51–54, half-open degree intervals. Only strength uses these; legacy
# D1 dignity labels are deliberately not changed by this phase.
MOOLATRIKONA = dict(zip(CLASSICAL, ((4, 0, 20), (1, 3, 30), (0, 0, 12),
                                  (5, 15, 20), (8, 0, 10), (6, 0, 15), (10, 0, 20))))
LORDS = tuple(SIGN_LORDS[s.title()].lower() for s in RASIS)
WEEK = ("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")
HORA = ("saturn", "jupiter", "mars", "sun", "venus", "mercury", "moon")
DISC_ARCSECONDS = {"mars": 9.4, "mercury": 6.6, "jupiter": 190.4, "venus": 16.6, "saturn": 158.0}
SOURCE = {
    "uchcha": "Raman1992:20", "saptavargaja": "Raman1992:24-30;BPHS3:51-54",
    "ojayugma": "Raman1992:31", "kendra": "Raman1992:32-35", "drekkana": "Raman1992:36-39",
    "sthana": "Raman1992:40", "dig": "Raman1992:41-45", "nathonnata": "Raman1992:48-51",
    "paksha": "Raman1992:55;named_classical_seven_nature_v1", "tribhaga": "Raman1992:56-57",
    "abda": "Raman1992:59-65", "masa": "Raman1992:61-66", "vara": "Raman1992:62-67",
    "hora": "Raman1992:68-70", "ayana": "Raman1992:73-75", "yuddha": "Raman1992:76-77",
    "kala": "Raman1992:78", "cheshta": "Raman1992:105-107;luminary_allocation_pp89-90",
    "naisargika": "BPHS27:14", "drik": "Raman1992:110-120", "total": "Raman1992:121;BPHS27:32-33",
}
# Names existing arithmetic; does not change the composite method, Fact IDs,
# formula version, acceptance gates, or production calculation profile.
COMPONENT_METHOD_IDS = {
    "uchcha": "raman_20_shortest_debilitation_arc_v1",
    "saptavargaja": "raman_24_30_seven_vargas_d1_compound_bphs_mt_v1",
    "ojayugma": "raman_31_d1_d9_parity_v1",
    "kendra": "raman_32_35_whole_sign_house_v1",
    "drekkana": "raman_36_39_ten_degree_parts_v1",
    "sthana": "raman_40_five_child_sum_v1",
    "dig": "raman_41_45_canonical_asc_mc_v1",
    "nathonnata": "raman_48_51_apparent_clock_fold_v1",
    "paksha": "shortest_elongation_classical_seven_waxing_nature_v1",
    "tribhaga": "raman_56_57_sunrise_sunset_thirds_v1",
    "abda": "raman_59_65_ahargana_360_day_year_v1",
    "masa": "raman_61_66_ahargana_30_day_month_v1",
    "vara": "raman_62_67_sunrise_weekday_v1",
    "hora": "raman_68_70_fixed_hour_from_sunrise_v1",
    "ayana": "raman_73_75_tropical_15_degree_kranti_v1",
    "yuddha": "raman_76_77_disc_difference_pre_ayana_v1",
    "kala": "raman_78_nine_child_sum_v1",
    "cheshta": CHESHTA_METHOD_ID,
    "naisargika": "bphs_27_14_rank_times_60_over_7_v1",
    "drik": DRIG_METHOD_ID,
    "total": "sixfold_sum_no_additional_luminary_cheshta_v1",
}


def drig_method_report():
    """Method identity is independent of a coincidentally matching result."""
    return {
        "current_method": {"method_id": DRIG_METHOD_ID, "implemented": True,
            "tested": True, "reference_matched": False, "source": SOURCE["drik"]},
        "parasara_reference_method": {"method_id": PARASARA_REFERENCE_DRIG_METHOD_ID,
            "implemented": False, "tested": False, "reference_matched": False,
            "reason": "reference UI identity known; exact compatible kernel and nature policy unverified"},
        "production_enabled": False,
    }


def _digest(data):
    return sha256(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _number(value, label, lower=None, upper=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ValueError(f"{label} must be finite numeric input")
    if (lower is not None and value < lower) or (upper is not None and value >= upper):
        raise ValueError(f"{label} outside supported range")
    return float(value)


def angular_distance(a, b):
    return abs((a - b + 180) % 360 - 180)


def uchcha_bala(planet, longitude):
    return angular_distance(_number(longitude, "longitude", 0, 360), DEBILITATION[planet]) / 3


def dig_bala(planet, longitude, ascendant, midheaven):
    weak = {"sun": (midheaven + 180) % 360, "mars": (midheaven + 180) % 360,
            "moon": midheaven, "venus": midheaven, "mercury": (ascendant + 180) % 360,
            "jupiter": (ascendant + 180) % 360, "saturn": ascendant}
    return angular_distance(longitude, weak[planet]) / 3


def kranti_from_tropical(longitude):
    """Raman §73's piecewise kranti, NOT modern latitude-aware declination."""
    longitude = _number(longitude, "tropical longitude", 0, 360)
    angle = min(longitude % 180, 180 - longitude % 180)
    increments = (362, 341, 299, 236, 150, 52)  # arcminutes, successive 15° bins
    parts, rest = divmod(angle, 15)
    n = int(parts)
    arcminutes = sum(increments[:n]) + (increments[n] * rest / 15 if n < 6 else 0)
    return arcminutes / 60 * (1 if longitude < 180 else -1)


def ayana_bala(planet, tropical):
    kranti = kranti_from_tropical(tropical)
    signed = abs(kranti) if planet == "mercury" else (-kranti if planet in {"moon", "saturn"} else kranti)
    return (24 + signed) * 60 / 48 * (2 if planet == "sun" else 1)


def cheshta_bala(true_longitude, mean_longitude, seeghrochcha):
    """Shortest-branch midpoint. Antipodal mean/true has no unique midpoint."""
    true, mean, apogee = (_number(x, "motion longitude", 0, 360)
                          for x in (true_longitude, mean_longitude, seeghrochcha))
    step = (true - mean + 180) % 360 - 180
    if abs(step) == 180:
        raise ValueError("antipodal_mean_true_midpoint_unresolved")
    return angular_distance(apogee, (mean + step / 2) % 360) / 3


@dataclass(frozen=True)
class ClassicalMotionInputs:
    """Strength-only input record, NOT a birth-to-angle provider.

    Callers retain canonical instant/profile identity and source provenance.
    Missing classical angles stay None. Construction neither calculates angles
    nor proves frame compatibility, and never enables any acceptance gate.
    """
    planet: str
    true_longitude: float
    madhya_longitude: float | None
    seeghrochcha_longitude: float | None
    provider_id: str | None
    provider_version: str | None
    provenance: tuple[str, ...]
    calculation_profile_id: str
    calculation_profile_fingerprint: str
    julian_day_ut: float

    def __post_init__(self):
        if self.planet not in MOVING:
            raise ValueError("classical motion inputs require a non-luminary planet")
        _number(self.true_longitude, "true_longitude", 0, 360)
        for label in ("madhya_longitude", "seeghrochcha_longitude"):
            value = getattr(self, label)
            if value is not None:
                _number(value, label, 0, 360)
        _number(self.julian_day_ut, "canonical birth JD")
        if (self.provider_id is None) != (self.provider_version is None):
            raise ValueError("provider identity requires both id and version")
        labels = (self.calculation_profile_id, self.calculation_profile_fingerprint)
        if self.provider_id is not None:
            labels += (self.provider_id, self.provider_version)
        if (not isinstance(self.provenance, tuple) or not self.provenance
                or any(not isinstance(v, str) or not v.strip() for v in (*labels, *self.provenance))):
            raise ValueError("nonempty immutable provenance and canonical identity required")


def classical_motion_provider_status():
    """Algorithm acceptance, independent of the tested record and Bala formula."""
    return {"status": "UNRESOLVED", "provider_id": None, "provider_version": None,
            "implemented": False, "tested": False, "reference_matched": False,
            "production_enabled": False,
            "input_contract": {"version": "1.0.0", "implemented": True, "tested": True},
            "swiss_mean_element_equivalence": "SEMANTICALLY_UNVERIFIED",
            "birth_to_angle_validation": {"status": "NOT_RUN_PROVIDER_UNRESOLVED",
                                          "accepted_independent_reference_cases": 0},
            "blockers": ["classical_table_conflicts", "source_to_canonical_frame_unresolved",
                         "source_epoch_time_bridge_unverified", "independent_raw_angle_coverage_missing"]}


def cheshta_input_contract():
    """Research contract only; leaves existing calculation/fact identities intact."""
    return {
        "cheshta_method_id": CHESHTA_METHOD_ID, "formula_version": FORMULA_VERSION,
        "required_inputs": {
            "true_longitude": "canonical raw geocentric sidereal ecliptic longitude of date",
            "mean_longitude": "classical Madhya; Mercury/Venus use mean Sun, outer planets their own mean",
            "seeghrochcha": "outer planets use mean Sun; Mercury/Venus use separate classical rapid means",
        },
        "unit": "degree", "range": "[0,360)",
        "frame_requirement": "all three angles must share the same zodiac origin and epoch convention",
        "source_definition": "Raman1992 sections 87-107; docs/research/cheshta_bala_inputs.md",
        "not_direct_inputs": ["speed", "mean_speed", "retrograde", "mean_anomaly", "manda_anomaly"],
        "branch": "shortest mean-to-true arc; exact antipodes unresolved",
        "applicable_planets": list(MOVING),
        "luminaries": "zero ADDITIONAL Cheshta; Sun Ayana/Moon Paksha already allocated in Kala",
        "automatic_input_provider": "UNRESOLVED",
        "provider_status": classical_motion_provider_status(),
        "reference_matched": False,
    }


def aspect_value(planet, angle, *, method_id=DRIG_METHOD_ID):
    """Directed angular Drishti with an explicit, source-named kernel.

    Default Raman arithmetic is unchanged. The opt-in BPHS translation kernel
    does not select a benefic policy, identify JHora's complete method, or enable
    strength in production. Textual interval jumps are retained, not smoothed.
    """
    if method_id not in {DRIG_METHOD_ID, BPHS26_ASPECT_METHOD_ID, JHORA8_ASPECT_METHOD_ID}:
        raise ValueError(f"Drig method not implemented: {method_id}")
    angle = _number(angle, "directed aspect angle", 0, 360)
    if method_id == JHORA8_ASPECT_METHOD_ID:
        if planet == "jupiter" and (120 <= angle < 150 or 240 <= angle < 270):
            return 60 - (2 if angle < 150 else 1.5) * (angle % 30)
        return aspect_value(planet, angle, method_id=BPHS26_ASPECT_METHOD_ID)
    if method_id == BPHS26_ASPECT_METHOD_ID:
        if planet not in CLASSICAL:
            raise ValueError("BPHS aspects require a classical planet")
        degree = angle % 30
        if planet == "saturn":
            if 30 <= angle < 60:
                return 2 * degree
            if 60 <= angle < 90:
                return 60 - degree / 2
            if 240 <= angle < 270:
                return 30 + degree
            if 270 <= angle < 300:
                return 60 - 2 * degree
        elif planet == "mars":
            if 60 <= angle < 90:
                return 15 + 1.5 * degree
            if 90 <= angle < 120 or 210 <= angle < 240:
                return 60 - degree
            if 180 <= angle < 210:
                return 60.0
        elif planet == "jupiter":
            if 90 <= angle < 120 or 210 <= angle < 240:
                return 45 + degree / 2
            if 120 <= angle < 150 or 240 <= angle < 270:
                return 60 - degree
        # Other intervals use ordinary aspects, without Raman special bonuses.
        return aspect_value("sun", angle)
    if angle < 30 or angle >= 300:
        ordinary = 0.0
    elif angle < 60:
        ordinary = (angle - 30) / 2
    elif angle < 90:
        ordinary = angle - 60 + 15
    elif angle < 120:
        ordinary = (120 - angle) / 2 + 30
    elif angle < 150:
        ordinary = 150 - angle
    elif angle < 180:
        ordinary = (angle - 150) * 2
    else:
        ordinary = (300 - angle) / 2
    special = 0
    if planet == "mars" and (90 <= angle < 120 or 210 <= angle < 240):
        special = 15
    elif planet == "jupiter" and (120 <= angle < 150 or 240 <= angle < 270):
        special = 30
    elif planet == "saturn" and (60 <= angle < 90 or 270 <= angle < 300):
        special = 45
    return ordinary + special


@dataclass(frozen=True)
class BalaFact:
    fact_id: str
    planet: str
    component: str
    value_virupas: float | None
    method_id: str
    formula_version: str
    calculation_profile_id: str
    source: str
    inputs: dict
    dependency_fact_ids: tuple[str, ...]
    unresolved_reasons: tuple[str, ...] = ()
    unit: str = "virupa"

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class PlanetShadbala:
    planet: str
    fact_id: str
    method_id: str
    formula_version: str
    calculation_profile_id: str
    components: dict[str, BalaFact]
    subcomponents: dict[str, BalaFact]
    total_virupas: float | None
    total_rupas: float | None
    required_rupas: float
    strength_percent: float | None
    completeness: str
    unresolved_reasons: tuple[str, ...]
    dependency_fact_ids: tuple[str, ...]
    source: str

    def to_dict(self):
        return asdict(self)

    def display(self, digits=2):
        """Separate presentation projection; never modifies raw facts/identity."""
        values = {k: getattr(self, k) for k in ("total_virupas", "total_rupas", "required_rupas", "strength_percent")}
        return {k: round(v, digits) if v is not None else None for k, v in values.items()}


@dataclass(frozen=True)
class ShadbalaEvaluation:
    planets: dict[str, PlanetShadbala]
    input_facts: dict[str, dict]

    def to_dict(self):
        return asdict(self)


def _compound_score(planet, lord, signs):
    natural = 1 if lord.title() in NATURAL_FRIENDS[planet.title()] else (
        -1 if lord.title() in NATURAL_ENEMIES[planet.title()] else 0)
    temporary = 1 if (signs[lord] - signs[planet]) % 12 in {1, 2, 3, 9, 10, 11} else -1
    return {-2: 1.875, -1: 3.75, 0: 7.5, 1: 15, 2: 22.5}[natural + temporary]


def saptavargaja_bala(planet, longitude, natal_signs, varga_signs):
    """Return unrounded seven-varga sum AND independently inspectable weights."""
    mt_sign, low, high = MOOLATRIKONA[planet]
    contributions = {}
    for division in VARGAS:
        sign = varga_signs[division]
        lord = LORDS[sign]
        if division == "d1" and sign == mt_sign and low <= longitude % 30 < high:
            value = 45.0
        elif lord == planet:
            value = 30.0
        else:
            value = _compound_score(planet, lord, natal_signs)
        contributions[division] = {"sign": sign, "lord": lord, "virupas": value}
    return sum(c["virupas"] for c in contributions.values()), contributions


def _temporal_lords(time):
    previous, sunset, following, jd = (time.get(k) for k in
        ("previous_sunrise_jd", "sunset_jd", "next_sunrise_jd", "julian_day_ut"))
    if any(v is None for v in (previous, sunset, following, jd)) or not time.get("solar_day_date"):
        return None
    for v in (previous, sunset, following, jd):
        _number(v, "solar event JD")
    if not previous <= jd < following or not previous < sunset < following:
        raise ValueError("solar interval must bracket birth with [start,end) ownership")
    if following - previous >= 1.5:
        raise ValueError("polar/non-daily solar interval unsupported")
    day = date.fromisoformat(time["solar_day_date"])
    weekday = WEEK[(day.weekday() + 1) % 7]
    # Raman's condensed Ahargana counts epoch day as 1 (§63, examples 23–26).
    ahargana = (day - date(1827, 5, 2)).days + 1
    year_lord = WEEK[(3 + 3 * (ahargana // 360)) % 7]  # origin Wednesday
    month_lord = WEEK[(3 + 2 * (ahargana // 30)) % 7]
    day_birth = jd < sunset
    start, end = (previous, sunset) if day_birth else (sunset, following)
    part = 0 if jd < start + (end - start) / 3 else (1 if jd < start + 2 * (end - start) / 3 else 2)
    third_lord = (("mercury", "sun", "saturn") if day_birth else ("moon", "venus", "mars"))[part]
    elapsed_hours = (jd - previous) * 24
    return {"abda": year_lord, "masa": month_lord, "vara": weekday,
            "hora": HORA[(HORA.index(weekday) + int(elapsed_hours)) % 7],
            "tribhaga": third_lord, "ahargana": ahargana, "elapsed_hours": elapsed_hours,
            "day_birth": day_birth, "third_index": part}


def calculate_shadbala(chart, *, method_id, time_context=None, motion_inputs=None):
    """Consume canonical natal/varga data, not display degrees or old scores.

    Optional motion_inputs[p] requires mean_longitude, seeghrochcha,
    calculation_profile_id, julian_day_ut, method_id and source_id. Providing it
    supplies arithmetic inputs, NOT reference certification. Automatic generation
    of mean positions is intentionally unresolved; see the source audit.
    """
    if method_id != METHOD_ID:
        raise ValueError(f"unsupported Shadbala method: {method_id}")
    a = deepcopy(chart.calculation_config.get("astronomy_context", {}))
    profile = chart.calculation_config.get("calculation_profile", {})
    if a.get("birth_precision") not in {"MINUTE", "SECOND"} or chart.division != "d1":
        raise ValueError("Shadbala requires an exact canonical D1")
    pid = a.get("calculation_profile_id")
    if not pid or pid != profile.get("profile_id") or a.get("calculation_profile_fingerprint") != profile.get("fingerprint"):
        raise ValueError("canonical/profile identity mismatch")
    if profile.get("house_method") != "whole_sign":
        raise ValueError("unsupported house profile")
    jd = _number(a["julian_day_ut"], "birth JD")
    latitude = _number(a["latitude"], "latitude")
    longitude = _number(a["longitude"], "longitude")
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("invalid canonical location")
    asc = _number(a["ascendant_longitude"], "ASC", 0, 360)
    mc = a.get("midheaven_longitude")
    if mc is not None:
        mc = _number(mc, "MC", 0, 360)
    positions = {p["planet"].lower(): p for p in a["grahas"]}
    if len(positions) != len(a["grahas"]):
        raise ValueError("duplicate canonical graha")
    raw, tropical, vargas = {}, {}, {}
    for p in CLASSICAL:
        atom = positions[p]
        if atom.get("ephemeris_fallback") is not False:
            raise ValueError("unverified/fallback ephemeris input")
        raw[p] = _number(atom["sidereal_longitude"], p, 0, 360)
        tropical[p] = _number(atom["tropical_longitude"], p, 0, 360)
        vargas[p] = {"d1": int(raw[p] // 30)}
        for division in VARGAS[1:]:
            data = chart.vargas.get(division, {})
            expected = profile.get("varga_methods", {}).get(division, {})
            if (not data.get("method_id") or data.get("method_id") != expected.get("method_id")
                    or data.get("formula_version") != expected.get("formula_version")):
                raise ValueError(f"missing/mismatched {division} method")
            sign = data.get("grahas", {}).get(p, {}).get("rasi")
            if sign not in RASIS:
                raise ValueError(f"missing {division} sign for {p}")
            vargas[p][division] = RASIS.index(sign)
    time = deepcopy(time_context) if time_context is not None else {"julian_day_ut": jd}
    if time_context is not None:
        if (time.get("calculation_profile_id") != pid or time.get("julian_day_ut") != jd
                or time.get("method_id") != "solar-centre-no-refraction-apparent-time-v1"):
            raise ValueError("time context belongs to another instant/profile/method")
    temporal = _temporal_lords(time)
    hour = time.get("apparent_solar_hour")
    if hour is not None:
        hour = _number(hour, "apparent solar hour", 0, 24)
    motions = deepcopy(motion_inputs or {})
    if set(motions) - set(MOVING):
        raise ValueError("motion inputs apply only to classical non-luminaries")
    signs = {p: int(raw[p] // 30) for p in CLASSICAL}
    waxing = 0 < (raw["moon"] - raw["sun"]) % 360 < 180
    malefics = {"sun", "mars", "saturn"} | (set() if waxing else {"moon"})
    if any(signs[p] == signs["mercury"] for p in malefics):
        malefics.add("mercury")
    nature = {p: p not in malefics for p in CLASSICAL}
    # Environment-specific ephemeris paths are not numerical inputs/Fact identity.
    identity = {"profile": pid, "fingerprint": profile["fingerprint"], "jd": jd,
                "latitude": latitude, "longitude": longitude, "asc": asc, "mc": mc,
                "sidereal": raw, "tropical": tropical, "vargas": vargas}
    input_id = "fact.vedic.strength.input." + _digest(identity)
    time_id = "fact.vedic.strength.solar_time." + _digest({"input": input_id, "time": time})
    facts = {p: {} for p in CLASSICAL}

    def put(p, name, value, inputs=None, dependencies=(), reasons=()):
        if value is not None:
            value = _number(value, name)
        payload = {"planet": p, "component": name, "method_id": method_id,
                   "formula_version": FORMULA_VERSION, "calculation_profile_id": pid,
                   "source": SOURCE[name], "value_virupas": value, "inputs": deepcopy(inputs or {}),
                   "dependency_fact_ids": (input_id, *dependencies), "unresolved_reasons": tuple(reasons)}
        fid = f"fact.vedic.shadbala.{p}.{name}." + _digest(payload)
        facts[p][name] = BalaFact(fact_id=fid, **payload)

    def aggregate(p, name, names):
        children = [facts[p][n] for n in names]
        missing = tuple(r for f in children for r in f.unresolved_reasons)
        value = sum(f.value_virupas for f in children) if all(f.value_virupas is not None for f in children) else None
        put(p, name, value, {"required_rupas": REQUIRED_RUPAS[p]} if name == "total" else {},
            dependencies=tuple(f.fact_id for f in children), reasons=missing)

    for p in CLASSICAL:
        lon, sign, degree = raw[p], signs[p], raw[p] % 30
        put(p, "uchcha", uchcha_bala(p, lon), {"sidereal_longitude": lon, "debilitation_longitude": DEBILITATION[p]})
        value, details = saptavargaja_bala(p, lon, signs, vargas[p])
        put(p, "saptavargaja", value, {"divisions": details, "D1_relationship_signs": signs,
                                      "moolatrikona_interval": MOOLATRIKONA[p]})
        parity = 1 if p in {"moon", "venus"} else 0  # zero-indexed even zodiac sign
        put(p, "ojayugma", 15.0 * sum(vargas[p][d] % 2 == parity for d in ("d1", "d9")),
            {"D1_sign": sign, "D9_sign": vargas[p]["d9"], "preferred_zero_based_parity": parity})
        house = (sign - int(asc // 30)) % 12 + 1
        put(p, "kendra", (60, 30, 15)[(house - 1) % 3], {"whole_sign_house": house})
        required_part = 0 if p in {"sun", "mars", "jupiter"} else (1 if p in {"mercury", "saturn"} else 2)
        put(p, "drekkana", 15.0 if int(degree // 10) == required_part else 0.0,
            {"degree": degree, "required_zero_based_part": required_part})
        aggregate(p, "sthana", STHANA)
        if mc is None and p in {"sun", "mars", "moon", "venus"}:
            put(p, "dig", None, reasons=("missing_canonical_midheaven",))
        else:
            put(p, "dig", dig_bala(p, lon, asc, mc if mc is not None else 0), {"longitude": lon, "asc": asc, "mc": mc})
        day_strength = min(hour, 24 - hour) * 5 if hour is not None else None
        natha = 60.0 if p == "mercury" else (None if day_strength is None else (
            day_strength if p in {"sun", "jupiter", "venus"} else 60 - day_strength))
        put(p, "nathonnata", natha, {"apparent_solar_hour": hour}, (time_id,),
            ("missing_apparent_solar_time",) if natha is None else ())
        bright = angular_distance(raw["moon"], raw["sun"]) / 3
        put(p, "paksha", (bright if nature[p] else 60 - bright) * (2 if p == "moon" else 1),
            {"moon_sun_angle": bright * 3, "benefic_nature": nature, "moon_multiplier": 2 if p == "moon" else 1})
        for name, points in (("tribhaga", 60), ("abda", 15), ("masa", 30), ("vara", 45), ("hora", 60)):
            value = 60.0 if name == "tribhaga" and p == "jupiter" else (
                None if temporal is None else float(points if temporal[name] == p else 0))
            put(p, name, value, temporal or {}, (time_id,), ("missing_solar_events",) if value is None else ())
        put(p, "ayana", ayana_bala(p, tropical[p]),
            {"tropical_longitude": tropical[p], "kranti_degrees": kranti_from_tropical(tropical[p]),
             "kranti_method": "raman_15_degree_table_latitude_ignored"})
        if p not in MOVING:
            put(p, "cheshta", 0.0, {"allocation": "no_additional_luminary_term_in_raman_total",
                                    "not_an_ishta_kashta_motion_input": True})
        elif p not in motions:
            put(p, "cheshta", None, reasons=("mean_longitude_seeghrochcha_provider_unresolved",))
        else:
            motion = motions[p]
            if not isinstance(motion, dict):
                raise ValueError(f"invalid motion input: {p}")
            if (motion.get("calculation_profile_id") != pid or motion.get("julian_day_ut") != jd
                    or any(not isinstance(motion.get(k), str) or not motion[k].strip()
                           for k in ("source_id", "method_id"))):
                raise ValueError(f"missing motion provenance or mismatched frame/epoch: {p}")
            try:
                value = cheshta_bala(lon, motion["mean_longitude"], motion["seeghrochcha"])
            except KeyError:
                put(p, "cheshta", None, motion, reasons=("missing_motion_component",))
            except ValueError as exc:
                if str(exc) != "antipodal_mean_true_midpoint_unresolved":
                    raise
                put(p, "cheshta", None, motion, reasons=(str(exc),))
            else:
                put(p, "cheshta", value, {"true_longitude": lon, **motion})
        rank = ("saturn", "mars", "mercury", "jupiter", "venus", "moon", "sun").index(p) + 1
        put(p, "naisargika", rank * 60 / 7, {"rank": rank, "divisor": 7})
        aspects = {other: {"directed_angle": (lon - raw[other]) % 360,
                           "signed_virupas": aspect_value(other, (lon - raw[other]) % 360) * (1 if nature[other] else -1)}
                   for other in CLASSICAL if other != p}
        put(p, "drik", sum(v["signed_virupas"] for v in aspects.values()) / 4,
            {"aspects": aspects, "benefic_nature": nature, "divisor": 4})

    # Yuddha uses pre-Ayana Kala; compute all candidates before assigning any
    # corrections so iteration order cannot affect the result.
    pairs = [(a, b) for i, a in enumerate(MOVING) for b in MOVING[i + 1:] if angular_distance(raw[a], raw[b]) < 1]
    for p in CLASSICAL:
        involving = [(a, b) for a, b in pairs if p in (a, b)]
        if not involving:
            put(p, "yuddha", 0.0, {"pairs": []})
            continue
        a, b = involving[0]
        multi = any(sum(q in pair for pair in pairs) > 1 for q in (a, b))
        if multi or raw[a] == raw[b] or abs(raw[a] - raw[b]) > 180:
            put(p, "yuddha", None, {"pairs": involving}, reasons=("yuddha_tie_wrap_or_multi_planet_unresolved",))
            continue
        inputs = [facts[q][n] for q in (a, b) for n in ("sthana", "dig", *KALA[:7])]
        refs = tuple(f.fact_id for f in inputs)
        if any(f.value_virupas is None for f in inputs):
            put(p, "yuddha", None, {"pair": (a, b)}, refs, ("yuddha_pre_strength_missing",))
            continue
        totals = {q: sum(facts[q][n].value_virupas for n in ("sthana", "dig", *KALA[:7])) for q in (a, b)}
        winner = min((a, b), key=raw.get)
        delta = abs(totals[a] - totals[b]) / abs(DISC_ARCSECONDS[a] - DISC_ARCSECONDS[b])
        put(p, "yuddha", delta * (1 if p == winner else -1),
            {"pair": (a, b), "winner": winner, "pre_strength_virupas": totals,
             "disc_arcseconds": {q: DISC_ARCSECONDS[q] for q in (a, b)}}, refs)

    results = {}
    for p in CLASSICAL:
        aggregate(p, "kala", KALA)
        aggregate(p, "total", SIX)
        total = facts[p]["total"]
        value = total.value_virupas
        results[p] = PlanetShadbala(p, total.fact_id, method_id, FORMULA_VERSION, pid,
            {k: facts[p][k] for k in SIX}, {k: f for k, f in facts[p].items() if k not in (*SIX, "total")},
            value, value / 60 if value is not None else None, REQUIRED_RUPAS[p],
            (value / 60) / REQUIRED_RUPAS[p] * 100 if value is not None else None,
            "complete" if value is not None else "partial", total.unresolved_reasons,
            total.dependency_fact_ids, total.source)
    input_facts = {
        input_id: {"fact_id": input_id, "method_id": "canonical_natal_and_existing_vargas_v1",
                   "formula_version": FORMULA_VERSION, "calculation_profile_id": pid, "values": identity},
        time_id: {"fact_id": time_id, "method_id": "solar-centre-no-refraction-apparent-time-v1",
                  "formula_version": FORMULA_VERSION, "calculation_profile_id": pid,
                  "dependency_fact_ids": (input_id,), "values": time},
    }
    return ShadbalaEvaluation(results, input_facts)


def capability_report():
    """Independent acceptance manifest, never an automatic numeric-result claim."""
    return {"method_id": METHOD_ID, "implemented": True, "tested": True,
            "reference_matched": False, "production_enabled": False,
            "automatic_mean_motion_provider_implemented": False,
            "phase4_complete": False,
            "components": {name: {"implemented": True, "tested": True,
                "reference_matched": False, "production_enabled": False,
                "method_id": COMPONENT_METHOD_IDS[name]} for name in SOURCE},
            "blockers": ["mean_longitude_seeghrochcha_provider_unresolved",
                         "full_component_reference_profile_unknown", "yuddha_edge_cases_unresolved"]}
