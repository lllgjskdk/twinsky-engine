"""Opt-in solar events for strength research; never called by normal chart casting.

Natal positions/ASC/MC come from AstronomyContext. This adapter supplies only
additional solar events and equation of time. No civil 06:00/18:00 fallback.
"""
from datetime import datetime, timedelta
from math import isfinite

from twinsky_engine import ephemeris as swe

from .swiss_state import swiss_locked

TIME_METHOD = "solar-centre-no-refraction-apparent-time-v1"


@swiss_locked
def strength_time_context(astronomy: dict) -> dict:
    if astronomy.get("birth_precision") not in {"MINUTE", "SECOND"}:
        raise ValueError("strength time requires exact birth precision")
    jd, lon, lat = (astronomy[k] for k in ("julian_day_ut", "longitude", "latitude"))
    if (not all(not isinstance(v, bool) and isinstance(v, (int, float)) and isfinite(v)
                for v in (jd, lon, lat)) or not (-180 <= lon <= 180 and -90 <= lat <= 90)):
        raise ValueError("invalid astronomical time/location")
    swe.set_ephe_path(astronomy["ephemeris_path"])
    swe.set_topo(lon, lat, 0.0)
    result = {
        "method_id": TIME_METHOD, "calculation_profile_id": astronomy["calculation_profile_id"],
        "julian_day_ut": jd, "observer_altitude_metres": 0.0,
        "requested_solar_flags": int(swe.FLG_SWIEPH | swe.FLG_TRUEPOS),
        "solar_event_flags": int(swe.BIT_DISC_CENTER | swe.BIT_NO_REFRACTION),
        "equation_of_time_days": None, "apparent_solar_hour": None,
        "previous_sunrise_jd": None, "sunset_jd": None, "next_sunrise_jd": None,
        "solar_day_date": None, "unresolved_reasons": [],
    }
    try:
        e = swe.time_equ(jd)  # Swiss §9.4: E = LAT - LMT, in days, input UT.
        result.update(equation_of_time_days=e, apparent_solar_hour=((jd + .5 + lon / 360 + e) % 1) * 24)
        events = {}
        for name, event in (("rise", swe.CALC_RISE), ("set", swe.CALC_SET)):
            found = set()
            for start in (jd - 1.5, jd - .5, jd + .5):
                status, times = swe.rise_trans(
                    start, swe.SUN, event | result["solar_event_flags"],
                    (lon, lat, 0.0), flags=result["requested_solar_flags"])
                if status == 0 and isfinite(times[0]):
                    found.add(times[0])
            events[name] = sorted(found)
        previous = max(t for t in events["rise"] if t <= jd)
        following = min(t for t in events["rise"] if t > jd)
        sunset = next(t for t in events["set"] if previous < t < following)
        if not 0 < following - previous < 1.5:
            raise ValueError("no ordinary sunrise-to-sunrise interval")
        # Traditional weekday is the local mean-solar date of the preceding
        # sunrise, not the UTC date and not the civil date after midnight.
        utc = datetime.fromisoformat(astronomy["birth_utc_datetime"])
        day = (utc + timedelta(days=previous - jd + lon / 360)).date()
        result.update(previous_sunrise_jd=previous, next_sunrise_jd=following,
                      sunset_jd=sunset, solar_day_date=day.isoformat())
    except (swe.Error, ValueError, StopIteration) as exc:
        result["unresolved_reasons"].append("solar_events_unavailable:" + type(exc).__name__)
    return result
