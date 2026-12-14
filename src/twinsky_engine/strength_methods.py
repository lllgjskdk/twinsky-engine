"""Source-named pure arithmetic. No reference-fixture or legacy-score imports."""
from math import sqrt

from . import shadbala as sb
from .ids import RASIS, SHODASHAVARGAS
from twinsky_engine._vendor.dashaflow.constants import NATURAL_ENEMIES, NATURAL_FRIENDS

SCHEMES = {
    "shad": dict(zip(("d1", "d2", "d3", "d9", "d12", "d30"), (6, 2, 4, 5, 2, 1))),
    "sapta": dict(zip(sb.VARGAS, (5, 2, 3, 2.5, 4.5, 2, 1))),
    "dasa": {d: (3 if d == "d1" else 5 if d == "d60" else 1.5)
             for d in (*sb.VARGAS, "d10", "d16", "d60")},
    "shodasa": {d: {"d1": 3.5, "d2": 1, "d3": 1, "d9": 3, "d16": 2, "d30": 1, "d60": 4}.get(d, .5)
                for d in SHODASHAVARGAS},
}


def bounded(value, label, maximum=60):
    value = sb._number(value, label)
    if not 0 <= value <= maximum:
        raise ValueError(f"{label} outside [0,{maximum}]")
    return value


def jhora_saptavargaja_signs(longitude):
    """D1, D2 Uma-Shambhu and standard Parasara D3/D7/D9/D12/D30 signs (zero-based).

    The varga settings of the reference two JHora component references (R1, R2).
    JHora uses its configured vargas inside Shadbala; with JHora 8 defaults those
    are the displayed ones, which production reads from the chart instead.
    """
    sign, degree = int(longitude // 30) % 12, longitude % 30
    odd = sign % 2 == 0

    def part(count):
        return min(int(degree / (30.0 / count)), count - 1)

    hora = part(2) if odd else 1 - part(2)
    seventh = (sign + part(7)) % 12 if odd else (sign + 6 + part(7)) % 12
    cuts = ((5, 0), (10, 10), (18, 8), (25, 2), (30, 6)) if odd else ((5, 1), (12, 5), (20, 11), (25, 9), (30, 7))
    return {"d1": sign, "d2": (sign * 2 + hora) % 12, "d3": (sign + 4 * part(3)) % 12, "d7": seventh,
            "d9": (sign * 9 + part(9)) % 12, "d12": (sign + part(12)) % 12,
            "d30": next(target for limit, target in cuts if degree < limit)}


def jhora_dig_reference(ascendant):
    """JHora 8 measures Dig Bala from the equal-house 10th cusp (ASC+270), not the true MC."""
    return (ascendant + 270) % 360


def jhora_nathonnata(planet, sun_longitude, ascendant):
    """Day strength is the Sun's distance from the equal-house IC (ASC+90) / 3."""
    if planet == "mercury":
        return 60.0
    day = sb.angular_distance(sun_longitude, (ascendant + 90) % 360) / 3
    return day if planet in {"sun", "jupiter", "venus"} else 60 - day


# --- JHora 8 conventions, decoded from the reference exports (docs/JHORA_PARITY.md).
JHORA_GENDER_THIRD = {"sun": 0, "mars": 0, "jupiter": 0, "mercury": 1, "saturn": 1, "moon": 2, "venus": 2}
JHORA_VIMSOPAKA_SCHEMES = {**SCHEMES, "sapta": {"d1": 5, "d2": 2, "d3": 3, "d7": 1, "d9": 2.5, "d12": 4.5, "d30": 2}}
JHORA_AYANA_SHIFT = 23.0
# The classical printed table (rank*60/7 truncated in places), not the exact fractions.
JHORA_NAISARGIKA = {"sun": 60.0, "moon": 51.43, "mars": 17.14, "mercury": 25.70, "jupiter": 34.28,
                    "venus": 42.85, "saturn": 8.57}
_NATURES = {"sun": False, "mars": False, "saturn": False, "jupiter": True, "venus": True,
            "rahu": False, "ketu": False}


MERCURY_MALEFIC_ORB = 15.0


def jhora_natures(longitudes):
    """Benefic flags for Paksha and Drik.

    The Moon is benefic once it is at least 90 degrees from the Sun (Shukla Ashtami
    to Krishna Ashtami). Mercury is benefic only while the Moon is, and only with no
    malefic (Sun, Mars, Saturn, Rahu, Ketu) within MERCURY_MALEFIC_ORB of it. The
    exports bound that orb to 12.41-16.66 degrees (Sun 12.41 away, malefic;
    Sun 16.66 away, benefic); Sun nearest at 21.2, is benefic.
    """
    moon = sb.angular_distance(longitudes["moon"], longitudes["sun"]) >= 90
    nature = {**{p: _NATURES[p] for p in sb.CLASSICAL if p in _NATURES}, "moon": moon}
    malefics = [p for p in ("sun", "mars", "saturn", "rahu", "ketu") if p in longitudes]
    nearest = min(malefics, key=lambda p: sb.angular_distance(longitudes[p], longitudes["mercury"]))
    distance = sb.angular_distance(longitudes[nearest], longitudes["mercury"])
    nature["mercury"] = moon and distance >= MERCURY_MALEFIC_ORB
    return nature, {"moon_sun_distance": sb.angular_distance(longitudes["moon"], longitudes["sun"]),
                    "mercury_nearest_malefic": nearest, "mercury_malefic_distance": distance}


def jhora_paksha(planet, longitudes, nature):
    bright = sb.angular_distance(longitudes["moon"], longitudes["sun"]) / 3
    return (bright if nature[planet] else 60 - bright) * (2 if planet == "moon" else 1)


def jhora_ayana(planet, sidereal):
    """Raman's 15-degree kranti table on sidereal + 23 degrees (a fixed shift, not the year's ayanamsa)."""
    return sb.ayana_bala(planet, (sb._number(sidereal, "sidereal longitude", 0, 360) + JHORA_AYANA_SHIFT) % 360)


def jhora_drekkana(planet, d1_sign, d3_sign):
    """15 when the D-3 sign is the 1st/5th/9th from the D-1 sign matching the planet's gender third."""
    third = {0: 0, 4: 1, 8: 2}.get((d3_sign - d1_sign) % 12)
    return 15.0 if third == JHORA_GENDER_THIRD[planet] else 0.0


def jhora_bhava_midpoints(ascendant):
    """Equal houses with the ascendant degree as the 1st house midpoint."""
    return {h: (sb._number(ascendant, "ASC", 0, 360) + 30 * (h - 1)) % 360 for h in range(1, 13)}


def jhora_aspect_contributions(target, longitude, longitudes, nature, *, bhava=False):
    """Signed quarter aspects; for houses Mercury and Jupiter count in full and Mercury is benefic."""
    longitude = sb._number(longitude, "target longitude", 0, 360)
    rows = []
    for p in sb.CLASSICAL:
        if p == target:
            continue
        angle = (longitude - sb._number(longitudes[p], p, 0, 360)) % 360
        value = sb.aspect_value(p, angle, method_id=sb.JHORA8_ASPECT_METHOD_ID)
        benefic = True if bhava and p == "mercury" else nature[p]
        factor = 1 if bhava and p in {"mercury", "jupiter"} else .25
        rows.append({"source_planet": p, "target_planet_or_house": target, "angular_difference": angle,
                     "aspect_type": sb.JHORA8_ASPECT_METHOD_ID, "aspect_fraction": value / 60,
                     "nature": "benefic" if benefic else "malefic", "aggregation_factor": factor,
                     "signed_virupa": value * factor * (1 if benefic else -1)})
    return rows


def jhora_vimsopaka(planet, scheme, varga_signs):
    """Own sign 20, else the compound relationship within that varga: 18/15/10/7/5.

    varga_signs maps each division to every graha's zero-based sign. Rahu and Ketu
    befriend Venus and Saturn, are enemies of the Sun, Moon and Mars, and never
    score own sign (the node relationships JHora also uses for Avasthas).
    """
    if scheme not in JHORA_VIMSOPAKA_SCHEMES:
        raise ValueError("unknown Vimsopaka scheme")
    if planet not in (*sb.CLASSICAL, "rahu", "ketu"):
        raise ValueError("unknown planet")
    rows = []
    for division, weight in JHORA_VIMSOPAKA_SCHEMES[scheme].items():
        signs = varga_signs[division]
        lord = sb.LORDS[signs[planet]]
        if lord == planet:
            dignity, viswa = "own", 20
        else:
            if planet in {"rahu", "ketu"}:
                natural = 1 if lord in {"venus", "saturn"} else -1 if lord in {"sun", "moon", "mars"} else 0
            else:
                natural = 1 if lord.title() in NATURAL_FRIENDS[planet.title()] else (
                    -1 if lord.title() in NATURAL_ENEMIES[planet.title()] else 0)
            temporary = 1 if (signs[lord] - signs[planet]) % 12 in {1, 2, 3, 9, 10, 11} else -1
            dignity, viswa = {-2: ("great_enemy", 5), -1: ("enemy", 7), 0: ("neutral", 10),
                              1: ("friend", 15), 2: ("great_friend", 18)}[natural + temporary]
        rows.append({"planet": planet, "scheme": scheme, "varga": division, "varga_sign": RASIS[signs[planet]],
                     "dignity": dignity, "weight": weight, "varga_viswa": viswa, "contribution": weight * viswa / 20})
    total = sum(r["contribution"] for r in rows)
    return {"planet": planet, "scheme": scheme, "contributions": rows, "total": total, "percent": total * 5}


def paksha_summary(longitudes):
    sun, moon = (sb._number(longitudes[p], p, 0, 360) for p in ("sun", "moon"))
    elongation = (moon-sun) % 360
    bright = min(elongation, 360-elongation)/3
    return {p: {"virupa": (bright if p in {"moon", "mercury", "jupiter", "venus"} else 60-bright)
                * (2 if p == "moon" else 1),
                "elongation": elongation, "folded_arc": bright*3,
                "phase": "waxing" if 0 < elongation < 180 else "waning" if 180 < elongation else "syzygy",
                "benefic": p in {"moon", "mercury", "jupiter", "venus"},
                "multiplier": 2 if p == "moon" else 1} for p in sb.CLASSICAL}


def aspect_nature(longitudes):
    """BPHS3.11 any-malefic role; PVR printed p14 n2 sign-conjunction scope.

PVR's separate majority-role rule is not selected. Nodes condition Mercury
when available, but never cast Shadbala aspects. Full Moon is bright.
"""
    waxing = 0 < (longitudes["moon"]-longitudes["sun"]) % 360 <= 180
    malefics = {"sun", "mars", "saturn"} | (set() if waxing else {"moon"})
    malefics |= {p for p in ("rahu", "ketu") if p in longitudes}
    companions = sorted(p for p in malefics if int(longitudes[p]//30) == int(longitudes["mercury"]//30))
    if companions:
        malefics.add("mercury")
    return {p: p not in malefics for p in sb.CLASSICAL}, companions


def aspect_contributions(target, longitude, longitudes, nature, *, bhava=False):
    longitude = sb._number(longitude, "target longitude", 0, 360)
    rows = []
    for p in sb.CLASSICAL:
        if p == target:
            continue
        angle = (longitude-sb._number(longitudes[p], p, 0, 360)) % 360
        method = sb.DRIG_METHOD_ID if bhava else sb.BPHS26_ASPECT_METHOD_ID
        value = sb.aspect_value(p, angle, method_id=method)
        benefic = True if bhava and p == "mercury" else nature[p]
        factor = 1 if bhava and p in {"mercury", "jupiter"} else .25
        rows.append({"source_planet": p, "target_planet_or_house": target, "angular_difference": angle,
                     "aspect_type": method, "aspect_fraction": value/60,
                     "nature": "benefic" if benefic else "malefic", "aggregation_factor": factor,
                     "signed_virupa": value*factor*(1 if benefic else -1)})
    return rows


# Raman §§76–77 only. No latitude/disc-overlap/JHora-trigger hybrid.
def participant_eligibility(planet):
    return planet in sb.MOVING


def geometry_inputs(a, b, longitudes):
    if a == b or not all(participant_eligibility(p) for p in (a, b)):
        raise ValueError("two distinct eligible Yuddha participants required")
    return {"longitudes": {p: sb._number(longitudes[p], p, 0, 360) for p in (a, b)},
            "disc_diameters_arcseconds": {p: sb.DISC_ARCSECONDS[p] for p in (a, b)},
            "source": "Raman1992 §§76–77 fixed bimba table; NOT modern apparent radii"}


def war_trigger(geometry):
    a, b = geometry["longitudes"].values()
    distance = abs(a-b)
    return min(distance, 360-distance) < 1


def winner(geometry):
    positions = geometry["longitudes"]
    a, b = positions.values()
    if a == b or abs(a-b) > 180:
        return None
    return min(positions, key=positions.get)


def prewar_strength(values):
    selected = [values[k] for k in ("sthana", "dig", *sb.KALA[:7])]
    return None if any(v is None for v in selected) else sum(sb._number(v, "prewar component") for v in selected)


def adjustment(geometry, prewar):
    if not war_trigger(geometry):
        return dict.fromkeys(geometry["longitudes"], 0.0)
    victor = winner(geometry)
    if victor is None or any(prewar[p] is None for p in geometry["longitudes"]):
        return dict.fromkeys(geometry["longitudes"], None)
    a, b = geometry["longitudes"]
    delta = abs(prewar[a]-prewar[b])/abs(geometry["disc_diameters_arcseconds"][a]-geometry["disc_diameters_arcseconds"][b])
    return {p: delta*(1 if p == victor else -1) for p in (a, b)}


def yuddha(longitudes, values):
    candidates = [geometry_inputs(a, b, longitudes) for i, a in enumerate(sb.MOVING) for b in sb.MOVING[i+1:]]
    pairs = [g for g in candidates if war_trigger(g)]
    prewar = {p: prewar_strength(values[p]) for p in sb.CLASSICAL}
    counts = {p: sum(p in g["longitudes"] for g in pairs) for p in sb.CLASSICAL}
    result = {p: {"virupa": 0.0, "pairs": [], "reason": None, "prewar": None} for p in sb.CLASSICAL}
    for geometry in pairs:
        cluster = any(counts[p] > 1 for p in geometry["longitudes"])
        changes = adjustment(geometry, prewar)
        for p in geometry["longitudes"]:
            value = None if cluster else changes[p]
            result[p] = {"virupa": value, "pairs": [g for g in pairs if p in g["longitudes"]],
                         "winner": winner(geometry), "prewar": {q: prewar[q] for q in geometry["longitudes"]},
                         "reason": "source_undefined_tie_wrap_cluster_or_missing_prewar" if value is None else None}
    return result


winner_rule = winner
bala_adjustment = adjustment


def bhava_geometry(ascendant, midheaven):
    """Raman Manual §§83–90: ecliptic quadrant trisection and Sandhi means.

Canonical sidereal ASC/MC are inputs, not Western house cusps. Refuse reversed
or degenerate polar quadrants instead of inventing an equal-house fallback.
"""
    asc = sb._number(ascendant, "ASC", 0, 360)
    mc = sb._number(midheaven, "MC", 0, 360)
    angles = [asc, (mc+180) % 360, (asc+180) % 360, mc, asc]
    arcs = [(b-a) % 360 for a, b in zip(angles, angles[1:])]
    if any(not 0 < arc < 180 for arc in arcs) or abs(sum(arcs)-360) > 1e-8:
        raise ValueError("UNSUPPORTED: reversed or degenerate Bhava quadrants")
    mids = [(angles[q]+arcs[q]*i/3) % 360 for q in range(4) for i in range(3)]
    ends = [(mids[i]+(mids[(i+1) % 12]-mids[i]) % 360/2) % 360 for i in range(12)]
    return [{"house": i+1, "start": ends[(i-1) % 12], "midpoint": mids[i], "end": ends[i],
             "method_id": "raman_manual_quadrant_trisection_v1"} for i in range(12)]


def planet_phala(uchcha, motion_arc, *, method="raman_ishta_kashta_v1"):
    if method not in {"raman_ishta_kashta_v1", "parasara_rashmi_v1"}:
        raise ValueError("unknown PlanetPhala method")
    u = bounded(uchcha, "Uchcha")
    if motion_arc is None:
        result = {"method_id": method, "ishta": None, "kashta": None, "motion_arc": None,
                  "reason": "classical_motion_input_unavailable"}
        if method == "parasara_rashmi_v1":
            result.update(uchcha_rashmi=1+u/10, cheshta_rashmi=None, subha_rashmi=None, asubha_rashmi=None)
        return result
    arc = bounded(motion_arc, "reduced motion arc", 180)
    c = arc/3
    if method == "raman_ishta_kashta_v1":
        return {"method_id": method, "uchcha": u, "motion_arc": arc, "cheshta": c,
                "ishta": sqrt(u*c), "kashta": sqrt((60-u)*(60-c))}
    ur, cr = 1+u/10, 1+arc/30
    subha = (ur+cr)/2
    ishta = 5*(ur+cr-2)
    return {"method_id": method, "uchcha_rashmi": ur, "cheshta_rashmi": cr,
            "subha_rashmi": subha, "asubha_rashmi": 8-subha,
            "ishta": ishta, "kashta": 60-ishta, "motion_arc": arc}


def bhava_dig(house, midpoint):
    if isinstance(house, bool) or not isinstance(house, int) or not 1 <= house <= 12:
        raise ValueError("house must be integer 1..12")
    midpoint = sb._number(midpoint, "Bhava Madhya", 0, 360)
    sign, degree = int(midpoint//30), midpoint % 30
    if sign in {2, 5, 6, 10} or sign == 8 and degree < 15:
        kind, weak = "nara", 7
    elif sign in {3, 11} or sign == 9 and degree >= 15:
        kind, weak = "jalachara", 10
    elif sign == 7:
        kind, weak = "keeta", 1
    else:
        kind, weak = "chathushpada", 4
    steps = (house-weak) % 12
    return {"house": house, "midpoint": midpoint, "sign_type": kind, "weak_house": weak,
            "virupa": min(steps, 12-steps)*10}


def vimsopaka(planet, scheme, natal_signs, vargas, varga_methods):
    if scheme not in SCHEMES:
        raise ValueError("unknown Vimsopaka scheme")
    if planet not in (*sb.CLASSICAL, "rahu", "ketu"):
        raise ValueError("unknown planet")
    if planet not in sb.CLASSICAL:
        return {"planet": planet, "scheme": scheme, "contributions": [], "total": None, "percent": None,
                "reason": "SOURCE_UNDEFINED"}
    rows = []
    for division, weight in SCHEMES[scheme].items():
        entry = varga_methods.get(division, {})
        if not entry.get("method_id") or not entry.get("formula_version"):
            raise ValueError(f"missing Varga method identity: {division}")
        sign = vargas[division]
        if isinstance(sign, bool) or not isinstance(sign, int) or not 0 <= sign < 12:
            raise ValueError("invalid Varga sign")
        lord = sb.LORDS[sign]
        if planet == lord:
            dignity, viswa = "own", 20
        else:
            natural = 1 if lord.title() in NATURAL_FRIENDS[planet.title()] else -1 if lord.title() in NATURAL_ENEMIES[planet.title()] else 0
            temporary = 1 if (natal_signs[lord]-natal_signs[planet]) % 12 in {1, 2, 3, 9, 10, 11} else -1
            dignity, viswa = {-2: ("great_enemy", 5), -1: ("enemy", 7), 0: ("neutral", 10),
                              1: ("friend", 15), 2: ("great_friend", 18)}[natural+temporary]
        rows.append({"planet": planet, "scheme": scheme, "varga": division,
                     "varga_method_id": entry["method_id"], "varga_formula_version": entry["formula_version"],
                     "varga_sign": RASIS[sign], "dignity": dignity, "weight": weight,
                     "varga_viswa": viswa, "contribution": weight*viswa/20})
    total = sum(r["contribution"] for r in rows)
    return {"planet": planet, "scheme": scheme, "contributions": rows, "total": total, "percent": total*5}
