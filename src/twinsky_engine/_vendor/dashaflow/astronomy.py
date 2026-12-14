"""Canonical unrounded astronomical primitives; no interpretation or parity data."""

from dataclasses import asdict, dataclass, replace
from datetime import datetime
import math

import pytz
from twinsky_engine import ephemeris as swe

from .calculation_profile import CalculationProfile
from .constants import PLANETS, ZODIAC_SIGNS
from .nakshatra import get_nakshatra
from .swiss_state import swiss_locked


class EphemerisFallbackError(RuntimeError):
    def __init__(self, metadata):
        self.metadata = metadata
        super().__init__(f"Swiss Ephemeris fallback: {metadata}")


def verify_flags(planet, requested, effective, jd, required):
    mask = swe.FLG_SWIEPH | swe.FLG_MOSEPH | swe.FLG_JPLEPH
    fallback = (requested & mask) != (effective & mask)
    if required and fallback:
        raise EphemerisFallbackError({"planet": planet, "julian_day_ut": jd,
                                      "requested_flags": requested,
                                      "effective_flags": effective})
    return fallback


def localize_birth(dob, time, timezone_id, local_datetime=None):
    timezone = pytz.timezone(timezone_id)
    if local_datetime is not None:
        if local_datetime.tzinfo is None:
            raise ValueError("Canonical local_datetime must be timezone-aware")
        return local_datetime.astimezone(timezone)
    return timezone.localize(datetime.fromisoformat(f"{dob}T{time}"), is_dst=None)


@swiss_locked
def julian_day(local):
    if local.tzinfo is None or local.utcoffset() is None:
        raise ValueError("Julian Day requires an explicitly resolved timezone")
    utc = local.astimezone(pytz.utc)
    hour = utc.hour + utc.minute / 60 + (utc.second + utc.microsecond / 1e6) / 3600
    return swe.julday(utc.year, utc.month, utc.day, hour, swe.GREG_CAL)


@dataclass(frozen=True)
class GrahaPosition:
    planet: str
    tropical_longitude: float
    sidereal_longitude: float
    latitude: float
    longitude_speed: float
    retrograde: bool
    sign: str
    sign_degree: float
    nakshatra: str
    pada: int
    nakshatra_lord: str
    nakshatra_elapsed_fraction: float
    effective_flags: int
    tropical_effective_flags: int
    ephemeris_fallback: bool
    derived_from: str | None = None


def _position(name, sidereal, tropical, effective, tropical_effective, fallback, derived=None):
    longitude = float(sidereal[0]) % 360
    nak = get_nakshatra(longitude)
    return GrahaPosition(name, float(tropical[0]) % 360, longitude, float(sidereal[1]),
                         float(sidereal[3]), sidereal[3] < 0,
                         ZODIAC_SIGNS[int(longitude / 30)], longitude % 30,
                         nak["name"], nak["pada"], nak["lord"], nak["elapsed_fraction"], effective,
                         tropical_effective, fallback, derived)


@swiss_locked
def planetary_positions(jd, profile, ephe_path, require_swiss=True):
    profile.configure(swe, ephe_path)
    flags = profile.planetary_flags(swe)
    bodies = dict(PLANETS)
    bodies["Rahu"] = swe.TRUE_NODE if profile.node_mode == "true_node" else swe.MEAN_NODE
    positions = []
    for name, body in bodies.items():
        sidereal, effective = swe.calc_ut(jd, body, flags)
        fallback = verify_flags(name, flags, effective, jd, require_swiss)
        # A distinct coordinate frame, not a second natal calculation downstream.
        # Do not reconstruct tropical longitude with a rounded/mean ayanamsa.
        tropical, tropical_effective = swe.calc_ut(jd, body, flags & ~swe.FLG_SIDEREAL)
        fallback |= verify_flags(name, flags, tropical_effective, jd, require_swiss)
        positions.append(_position(name, sidereal, tropical, effective, tropical_effective, fallback))
    rahu = positions[-1]
    ketu_lon = (rahu.sidereal_longitude + 180) % 360
    nak = get_nakshatra(ketu_lon)
    positions.append(replace(rahu, planet="Ketu", derived_from="Rahu_antipode",
                             tropical_longitude=(rahu.tropical_longitude + 180) % 360,
                             sidereal_longitude=ketu_lon, latitude=-rahu.latitude,
                             sign=ZODIAC_SIGNS[int(ketu_lon / 30)], sign_degree=ketu_lon % 30,
                             nakshatra=nak["name"], pada=nak["pada"], nakshatra_lord=nak["lord"],
                             nakshatra_elapsed_fraction=nak["elapsed_fraction"]))
    return tuple(positions)


@swiss_locked
def graha_longitude(jd, planet, profile, ephe_path, require_swiss=True):
    """One graha's sidereal longitude exactly as planetary_positions() gives it, without the other eight."""
    profile.configure(swe, ephe_path)
    flags = profile.planetary_flags(swe)
    sidereal, effective = swe.calc_ut(jd, PLANETS[planet], flags)
    verify_flags(planet, flags, effective, jd, require_swiss)
    return float(sidereal[0]) % 360


@dataclass(frozen=True)
class AstronomyContext:
    birth_local_datetime: datetime
    birth_utc_datetime: datetime
    birth_precision: str
    timezone_id: str
    resolved_utc_offset_seconds: float
    latitude: float
    longitude: float
    julian_day_ut: float
    calculation_profile_id: str
    calculation_profile_version: str
    calculation_profile_fingerprint: str
    ephemeris_engine: str
    ephemeris_version: str
    ephemeris_path: str
    requested_flags: int
    ayanamsa_unrounded: float
    ascendant_longitude: float
    grahas: tuple[GrahaPosition, ...]
    midheaven_longitude: float | None = None

    def to_dict(self):
        result = asdict(self)
        result["birth_local_datetime"] = self.birth_local_datetime.isoformat()
        result["birth_utc_datetime"] = self.birth_utc_datetime.isoformat()
        return result


@swiss_locked
def astronomy_context(local, lat, lon, timezone_id, profile, ephe_path,
                      birth_precision="MINUTE", require_swiss=True):
    if local.tzinfo is None or local.utcoffset() is None:
        raise ValueError("Canonical astronomy requires a timezone-aware instant")
    local = local.astimezone(pytz.timezone(timezone_id))
    if birth_precision not in {"MINUTE", "SECOND"}:
        raise ValueError("Canonical point calculation requires MINUTE or SECOND precision")
    if birth_precision == "MINUTE" and (local.second or local.microsecond):
        raise ValueError("MINUTE precision conflicts with nonzero seconds")
    if not all(math.isfinite(v) for v in (lat, lon)) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("Invalid geographic coordinates")
    profile.configure(swe, ephe_path)
    swe.set_topo(lon, lat, 0.0)
    jd = julian_day(local)
    ayanamsa = swe.get_ayanamsa_ut(jd)
    _, angles = swe.houses_ex(jd, lat, lon, profile.house_code, profile.planetary_flags(swe))
    # JHora 8's sidereal ascendant sits exactly one nutation in longitude (Δψ) ahead of
    # the Swiss Ephemeris sidereal one: verified to 0.05" on 13 JHora exports. The
    # midheaven is left as Swiss returns it; JHora exports do not print it.
    ascendant = (angles[0] + swe.calc_ut(jd, swe.ECL_NUT, 0)[0][2]) % 360
    grahas = planetary_positions(jd, profile, ephe_path, require_swiss)
    manifest = profile.to_dict()
    return AstronomyContext(local, local.astimezone(pytz.utc), birth_precision, timezone_id,
                            local.utcoffset().total_seconds(), lat, lon, jd,
                            manifest["profile_id"], manifest["profile_version"], manifest["fingerprint"],
                            manifest["ephemeris_engine"], manifest["ephemeris_version"], ephe_path,
                            profile.planetary_flags(swe), ayanamsa, float(ascendant), grahas,
                            float(angles[1]))
