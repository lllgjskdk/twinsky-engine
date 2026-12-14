"""TwinSky Engine: BaZi, Jyotish, matching and printable reports on NASA JPL DE440.

    from twinsky_engine import birth, bazi_chart, ashtakoota

    me = birth("1994-05-12T09:30", lat=1.29, lng=103.85, gender="female", timezone="Asia/Singapore")
    print(bazi_chart(me).pillars)   # {'year': '甲戌', 'month': '己巳', 'day': '戊戌', 'hour': '丙辰'}

BaZi runs offline. The Moon (for Ashtakoota) needs NASA JPL's DE440 excerpt, about 80 MB, once:
`python -m twinsky_engine.fetch`. ``twinsky_engine.ephemeris`` is a pyswisseph-compatible subset on
Skyfield + DE440 that can be used on its own.
"""

from __future__ import annotations

from datetime import datetime

from . import bazi as _bazi
from .analysis import cast_bundle
from .ashtakoota import pair_ashtakoota
from .bazi_supplement import bazi_supplement
from .chart_svg import (render_bazi_chart, render_bazi_details, render_varga_chart, render_vedic_chart,
                        render_vedic_svg)
from .jhora import jhora_systems
from .strength_engine import build_strength_graph
from .synastry import cross_chart_facts
from .vedic import cast as _cast_vedic, default_engine_config, transit_snapshot
from .schema import ChartBundle, PairChartBundle, VedicChart, VedicEngineConfig
from .matching import ashtakoota, moon_longitude
from .schema import BaziChart, BirthInput, SolarTimeMode, TimePrecision, ZiShiRule
from .solar_time import populate_solar_times
from .timezone import resolve_timezone, timezone_offset_hours

__all__ = [
    "ChartBundle", "PairChartBundle", "VedicChart", "VedicEngineConfig",
    "bazi_supplement", "build_strength_graph", "cast_bundle", "cross_chart_facts",
    "default_engine_config", "dual_chart", "jhora_systems", "pair_ashtakoota",
    "render_varga_chart", "render_vedic_chart", "render_vedic_svg", "transit_snapshot", "vedic_chart", "report_pdf",
    "BaziChart", "BirthInput", "SolarTimeMode", "TimePrecision", "ZiShiRule",
    "ashtakoota", "bazi_chart", "birth", "moon_longitude", "render_bazi_chart", "render_bazi_details",
]
__version__ = "0.2.0"


def birth(when: str | datetime, *, lat: float, lng: float, gender: str, timezone: str | None = None,
          precision: str = "exact") -> BirthInput:
    """A birth moment in local clock time. The timezone (IANA name) is looked up from the place when omitted.

    ``gender`` is "female" or "male": BaZi luck pillars run forward or backward by it and the year stem.
    BaZi reads true solar time from the longitude; set ``active_mode`` on the result to
    ``SolarTimeMode.STANDARD`` or ``SolarTimeMode.LONGITUDE_EOT`` for the other conventions.
    """
    moment = datetime.fromisoformat(when) if isinstance(when, str) else when
    zone = timezone or resolve_timezone(lat, lng)
    value = BirthInput(raw_datetime=moment, lat=lat, lng=lng, tz_offset=timezone_offset_hours(moment, zone),
                       gender=gender, precision=TimePrecision(precision))
    return populate_solar_times(value)


def bazi_chart(value: BirthInput, *, zishi_rule: str = "no_switch", luck_pillars: int = 8,
               annual_years: tuple[int, int] | None = None) -> BaziChart:
    """Four pillars, hidden stems, Ten Gods, luck pillars (大运) and annual pillars (流年)."""
    return _bazi.cast(value, ZiShiRule(zishi_rule), dayun_steps=luck_pillars, liunian_year_range=annual_years)


def vedic_chart(value: BirthInput, *, timezone: str) -> VedicChart:
    """Native D1 and all 19 divisional charts, including Vimshottari and yogas."""
    return _cast_vedic(value, default_engine_config(timezone))


def dual_chart(value: BirthInput, *, timezone: str, zishi_rule: str = "no_switch",
               luck_pillars: int = 10, annual_years: tuple[int, int] | None = None) -> ChartBundle:
    """Cast both systems once. Annual years are inclusive when supplied."""
    return cast_bundle(value, ZiShiRule(zishi_rule), default_engine_config(timezone),
                       dayun_steps=luck_pillars, liunian_year_range=annual_years)


def report_pdf(chart: VedicChart, *, fictional: bool = False) -> bytes:
    """Generate an eleven-page Jyotish report locally. Requires the pdf extra."""
    try:
        from .pdf import render
    except ModuleNotFoundError as error:
        if error.name == "reportlab":
            raise RuntimeError("Install twinsky-engine[pdf] to create reports") from error
        raise
    return render(chart, fictional=fictional)
