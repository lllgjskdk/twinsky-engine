"""Versioned Raman motion; historical unit-column experiment remains unchanged.

The production candidate is an explicit emended reading, not JHora-compatible.
No instantaneous speeds, orbital elements or retrograde flags enter the formula.
"""
from datetime import datetime, timedelta, timezone
from math import isfinite

EPOCH = datetime(1899, 12, 31, 18, 56, tzinfo=timezone.utc)  # 1900-01-01 00:00 LMT, 76 E
# Table's unit-day column only. Coarse printed precision is intentional; do not
# imply these rates reproduce the higher precision thousands/ten-thousands table.
UNIT_RATES = {"sun": .9856, "mars": .524, "jupiter": .08, "saturn": .03,
              "mercury_seeghra": 4.09, "venus_seeghra": 1.60}
EPOCH_ANGLES = {"sun": 257.4568, "mars": 270.22, "jupiter": 220.04,
                "saturn": 236.74, "mercury_seeghra": 164.0, "venus_seeghra": 328.51}
TABLE_PAGES = {"sun": 112, "mars": 113, "jupiter": 114, "saturn": 115,
               "mercury_seeghra": 116, "venus_seeghra": 117}

# Numerators are printed ten-thousands products with full turns restored using
# the unit column. Select the longest internally consistent row (Saturn 7, not
# the conflicting 8/9). This is source-table arithmetic, NOT a reference fit.
RATE_READINGS = {
    "sun": (90000, 88704.2389), "mars": (90000, 47161.74),
    "jupiter": (90000, 7478.67), "saturn": (70000, 2340.75),
    "mercury_seeghra": (90000, 368308.63), "venus_seeghra": (90000, 144193.18),
}
MOTION_METHOD = "raman_classical_motion_provider_v1"
DEFAULT_VARIANT = "raman_emended_v1"


def fractional_ujjain_year(birth):
    local = birth.astimezone(timezone.utc) + timedelta(hours=76/15)
    start = datetime(local.year, 1, 1, tzinfo=timezone.utc)
    end = datetime(local.year+1, 1, 1, tzinfo=timezone.utc)
    return local.year + (local-start)/(end-start)


def classical_motion_state(birth_utc, *, variant=DEFAULT_VARIANT):
    """Automatic mean/apogee state in the author's approximate Nirayana frame.

Manual §49 supplies (year-397)*50 1/3 arcsec and permits odd-day precession.
Fractional civil-year interpolation of annual corrections is an explicit
TwinSky emendation for continuity, not attributed verbatim to the author.
Printed prose variant retains integer-year corrections and their discontinuity.
"""
    state = epoch_state(birth_utc)
    if variant not in {DEFAULT_VARIANT, "raman_printed_v1"}:
        raise ValueError("unsupported Raman motion variant")
    if not 1600 <= birth_utc.year <= 2400:
        raise ValueError("UNSUPPORTED: classical motion outside tested 1600..2400 range")
    year = fractional_ujjain_year(birth_utc)
    t = year-1900 if variant == DEFAULT_VARIANT else state["birth_ujjain_year"]-1900
    mercury = .00133 if variant == DEFAULT_VARIANT else .0133
    venus = .0001 if variant == DEFAULT_VARIANT else .001
    corrections = {"sun": 0, "mars": 0, "jupiter": -(3.33+.0067*t),
                   "saturn": 5+.001*t, "mercury_seeghra": 6.67-mercury*t,
                   "venus_seeghra": -(5+venus*t)}
    rows = {}
    for key, (days, product) in RATE_READINGS.items():
        rate = product/days
        rows[key] = {"longitude": (EPOCH_ANGLES[key]+state["elapsed_days"]*rate+corrections[key]) % 360,
                     "rate_degrees_per_day": rate, "printed_product_degrees": product % 360,
                     "product_interval_days": days, "epoch_angle_degrees": EPOCH_ANGLES[key],
                     "correction_degrees": corrections[key], "source_id": "Raman1992",
                     "source_location": f"Table IV–IX p{TABLE_PAGES[key]}; §§94–103", "unit": "degree"}
    return {"method_id": MOTION_METHOD, "method_version": "2.0.0", "variant": variant,
            "epoch": state, "rows": rows, "correction_years": t,
            "ayanamsa_degrees": (year-397)*(50+1/3)/3600,
            "frame_method_id": "raman_manual49_approximate_nirayana_v1",
            "frame_source": "RamanManual §§44–49, pp19–23; Graha and Bhava Balas §6",
            "annual_interpolation": "fractional Ujjain calendar year" if variant == DEFAULT_VARIANT else "integer Ujjain calendar year",
            "ambiguity": "Emended table/prose reading; approximate classical frame, not modern Raman/Lahiri equivalence."}


def automatic_cheshta(astronomy, *, variant=DEFAULT_VARIANT):
    from .shadbala import MOVING, _number, cheshta_bala
    birth = datetime.fromisoformat(astronomy["birth_utc_datetime"])
    if birth.tzinfo is None or abs(birth.timestamp()/86400+2440587.5-astronomy["julian_day_ut"]) > 1e-8:
        raise ValueError("canonical birth instant/JD mismatch")
    state = classical_motion_state(birth, variant=variant)
    atoms = {p["planet"].lower(): p for p in astronomy["grahas"]}
    result = {}
    for p in MOVING:
        tropical = _number(atoms[p]["tropical_longitude"], p, 0, 360)
        true = (tropical-state["ayanamsa_degrees"]) % 360
        mean_key = "sun" if p in {"mercury", "venus"} else p
        seeghra_key = p+"_seeghra" if p in {"mercury", "venus"} else "sun"
        mean, seeghra = (state["rows"][k]["longitude"] for k in (mean_key, seeghra_key))
        value = cheshta_bala(true, mean, seeghra)
        result[p] = {"virupa": value, "true_longitude": true, "tropical_longitude": tropical,
                     "mean_longitude": mean, "seeghrochcha": seeghra, "reduced_kendra": value*3,
                     "motion_state": state, "proxy_or_legacy_used": False}
    return result


def epoch_state(birth_utc):
    if not isinstance(birth_utc, datetime) or birth_utc.tzinfo is None or birth_utc.utcoffset() is None:
        raise ValueError("aware birth UTC datetime required")
    birth = birth_utc.astimezone(timezone.utc)
    return {"epoch_utc": EPOCH.isoformat(), "epoch_local": "1900-01-01T00:00:00",
            "epoch_meridian_degrees_east": 76, "time_basis": "Ujjain local mean time, not IST or apparent time",
            "elapsed_days": (birth - EPOCH).total_seconds() / 86400,
            "birth_ujjain_year": (birth + timedelta(hours=76/15)).year,
            "source_id": "Raman1992", "source_location": "§§88–94, pp69–71",
            "unit": "mean solar day", "canonical_frame_certified": False}


def source_unit_rate_study(birth_utc, *, variant="raman_printed_prose_v1"):
    """Inspectable, deterministic study. Not accepted as a birth-to-Cheshta input.

Prose vs table coefficients are BOTH retained; neither is silently called errata.
Integer birth year is the literal annual correction variable, including its jump.
"""
    if variant not in {"raman_printed_prose_v1", "raman_printed_tables_v1"}:
        raise ValueError("unknown printed source variant")
    state = epoch_state(birth_utc)
    days, years = state["elapsed_days"], state["birth_ujjain_year"] - 1900
    if not isfinite(days):
        raise ValueError("nonfinite epoch interval")
    mercury_rate = .0133 if variant == "raman_printed_prose_v1" else .00133
    venus_rate = .001 if variant == "raman_printed_prose_v1" else .0001
    corrections = {"sun": 0, "mars": 0, "jupiter": -(3.33+.0067*years),
                   "saturn": 5+.001*years, "mercury_seeghra": 6.67-mercury_rate*years,
                   "venus_seeghra": -(5+venus_rate*years)}
    rows = {}
    for key, rate in UNIT_RATES.items():
        rows[key] = {"epoch_angle": EPOCH_ANGLES[key], "rate_degrees_per_day": rate,
                     "correction_degrees": corrections[key],
                     "longitude": (EPOCH_ANGLES[key] + days*rate + corrections[key]) % 360,
                     "source_id": "Raman1992", "source_location": f"Table IV–IX p{TABLE_PAGES[key]}; §§94–103",
                     "unit": "degree", "frame": "printed ex-precession source frame, origin unclosed"}
    return {"study_id": "raman_printed_unit_rate_study_v1", "variant": variant,
            "epoch": state, "rows": rows, "accepted_as_motion_input": False,
            "limitations": ["Unit rates are coarse, not a replacement for internally inconsistent multi-place product tables.",
                            "No source-to-canonical zodiac transformation certified.",
                            "Annual correction jumps at Ujjain year boundary are retained, not smoothed."]}


# JHora 8 reads the same Raman tables with three differences, found on 16 JHora
# charts (3 component tables, 13 PDF Ishta/Kashta pairs):
# - the mean planets are taken at the birth clock time read as local mean time,
#   i.e. UT + (zone offset - longitude/15);
# - true longitudes are the canonical (Lahiri) sidereal ones;
# - the Cheshta kendra midpoint is the plain average (true+mean)/2, without wrap.
# Venus' annual seeghra correction is the printed 0.001; Mercury's stays 0.00133.
# The two seeghra offsets are fitted (residual < 0.006 Virupa on all 80 values).
JHORA_VARIANT = "jhora8_v1"
JHORA_SEEGHRA_OFFSETS = {"mercury_seeghra": -0.0314, "venus_seeghra": -0.0258}
# The Sun's displayed Cheshta is its distance from this fixed sidereal point / 3.
JHORA_SUN_CHESHTA_POINT = 247.0


def jhora_mean_instant(astronomy):
    birth = datetime.fromisoformat(astronomy["birth_utc_datetime"])
    if birth.tzinfo is None:
        raise ValueError("aware birth UTC datetime required")
    offset = astronomy["resolved_utc_offset_seconds"] - astronomy["longitude"] * 240
    return birth + timedelta(seconds=offset)


def jhora_motion_state(astronomy):
    instant = jhora_mean_instant(astronomy)
    if not 1600 <= instant.year <= 2400:
        raise ValueError("UNSUPPORTED: classical motion outside tested 1600..2400 range")
    state = epoch_state(instant)
    t = fractional_ujjain_year(instant) - 1900
    corrections = {"sun": 0, "mars": 0, "jupiter": -(3.33+.0067*t), "saturn": 5+.001*t,
                   "mercury_seeghra": 6.67-.00133*t, "venus_seeghra": -(5+.001*t)}
    rows = {}
    for key, (days, product) in RATE_READINGS.items():
        correction = corrections[key] + JHORA_SEEGHRA_OFFSETS.get(key, 0)
        rows[key] = {"longitude": (EPOCH_ANGLES[key]+state["elapsed_days"]*product/days+correction) % 360,
                     "correction_degrees": correction, "unit": "degree"}
    return {"method_id": MOTION_METHOD, "variant": JHORA_VARIANT, "mean_instant_utc": instant.isoformat(),
            "epoch": state, "correction_years": t, "rows": rows}


def jhora_cheshta(astronomy):
    """Cheshta as JHora 8 prints it: five planets, plus the Sun/Moon display-only values."""
    from .shadbala import MOVING, _number, angular_distance
    state = jhora_motion_state(astronomy)
    atoms = {p["planet"].lower(): p for p in astronomy["grahas"]}
    true = {p: _number(atoms[p]["sidereal_longitude"], p, 0, 360) for p in (*MOVING, "sun", "moon")}
    result = {}
    for p in MOVING:
        mean_key = "sun" if p in {"mercury", "venus"} else p
        seeghra_key = p+"_seeghra" if p in {"mercury", "venus"} else "sun"
        mean, seeghra = (state["rows"][k]["longitude"] for k in (mean_key, seeghra_key))
        midpoint = (true[p]+mean)/2
        arc = angular_distance(seeghra, midpoint)
        result[p] = {"virupa": arc/3, "true_longitude": true[p], "mean_longitude": mean,
                     "seeghrochcha": seeghra, "midpoint": midpoint, "reduced_kendra": arc,
                     "motion_state": state, "proxy_or_legacy_used": False}
    sun_arc = angular_distance(true["sun"], JHORA_SUN_CHESHTA_POINT)
    moon_arc = angular_distance(true["moon"], true["sun"])
    result["sun"] = {"virupa": sun_arc/3, "reduced_kendra": sun_arc, "reference_point": JHORA_SUN_CHESHTA_POINT,
                     "counted_in_total": False}
    result["moon"] = {"virupa": moon_arc/3, "reduced_kendra": moon_arc, "reference": "Sun-Moon elongation",
                      "counted_in_total": False}
    return result
