"""校准时间用的区间分析：一段出生时间内盘面在哪一刻变化，以及整段都不变的事实。

命主照常按填写的时间排盘；校准时在其前后取一段时间，找出每个盘面事实发生
变化的确切时刻（二分到 1 秒），据此把区间切成候选段，并列出整段保持不变的事实。

取样与二分的依据：上升点与月亮黄经单调前进，八字四柱只会前进不会回退，
所以相邻取样点状态相同就说明其间没有变化；状态不同时递归二分，可以找出
同一取样间隔内的多次变化。其余行星只在留转附近可能来回越过边界，此时
移动量远小于一分钟取样所能跨越的距离。
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone as dt_timezone
from typing import Any, Callable

from . import ids
from .bazi import four_pillars
from .schema import BirthInput, VedicEngineConfig, ZiShiRule
from .solar_time import populate_solar_times

MAX_SPAN = timedelta(hours=4)
VEDIC_STEP = timedelta(minutes=1)
BAZI_STEP = timedelta(minutes=5)
RESOLUTION = timedelta(seconds=1)
NAKSHATRA_SPAN = 360.0 / 27
NAVAMSA_SPAN = 30.0 / 9
PADA_SPAN = NAKSHATRA_SPAN / 4
# 决定候选段的事实；其余行星事实只报告是否整段稳定及变化时刻。
SEGMENT_KEYS = ("lagna", "d9_lagna", "moon.nakshatra", "pillar.year", "pillar.month", "pillar.day", "pillar.hour")


def validate_time_range(start: datetime, end: datetime, *, max_span: timedelta = MAX_SPAN) -> None:
    """区间为出生地民用时间，先后有序且不超过 MAX_SPAN。"""
    if start.tzinfo is not None or end.tzinfo is not None:
        raise ValueError("校准时段须为出生地当地民用时间，不得附带 UTC 偏移")
    if not start < end:
        raise ValueError("校准时段的最早时间须早于最晚时间")
    if end - start > max_span:
        raise ValueError(f"校准时段最长 {max_span.total_seconds() / 3600:g} 小时")


def analyze_time_range(birth: BirthInput, zishi_rule: ZiShiRule, config: VedicEngineConfig,
                       range_start: datetime, range_end: datetime, *, max_span: timedelta = MAX_SPAN) -> dict[str, Any]:
    """返回 [range_start, range_end] 的候选段、整段不变的事实与全部变化时刻；时间均为出生地民用时间。"""
    validate_time_range(range_start, range_end, max_span=max_span)
    import pytz
    from twinsky_engine._vendor.dashaflow.astronomy import astronomy_context
    from twinsky_engine._vendor.dashaflow.calculation_profile import CalculationProfile
    from twinsky_engine._vendor.dashaflow.swiss_state import SWISS_LOCK

    zone = pytz.timezone(config.timezone)
    start, end = _utc(zone, range_start), _utc(zone, range_end)
    profile = CalculationProfile(config.node_type, config.karaka_scheme, config.varga_profile)

    def vedic_state(instant: datetime) -> dict[str, str]:
        context = astronomy_context(instant.astimezone(zone), birth.lat, birth.lng, config.timezone, profile,
                                    config.ephe_path, "SECOND", config.require_swiss_ephemeris)
        ascendant = context.ascendant_longitude % 360
        state = {"lagna": ids.RASIS[int(ascendant // 30)], "d9_lagna": ids.RASIS[int(ascendant // NAVAMSA_SPAN) % 12]}
        for position in context.grahas:
            name = position.planet.lower()
            longitude = position.sidereal_longitude % 360
            state[f"{name}.rasi"] = ids.RASIS[int(longitude // 30)]
            state[f"{name}.nakshatra"] = ids.NAKSHATRAS[int(longitude // NAKSHATRA_SPAN)]
            state[f"{name}.pada"] = str(int(longitude % NAKSHATRA_SPAN // PADA_SPAN) + 1)
        return state

    def bazi_state(instant: datetime) -> dict[str, str]:
        local = instant.astimezone(zone)
        moment = replace(birth, raw_datetime=local.replace(tzinfo=None),
                         tz_offset=local.utcoffset().total_seconds() / 3600)
        populate_solar_times(moment)
        return {f"pillar.{name}": value for name, value in four_pillars(moment, zishi_rule).items()}

    with SWISS_LOCK:
        vedic = _cached(vedic_state)
        vedic_changes = _changes(vedic, start, end, VEDIC_STEP)
    bazi = _cached(bazi_state)
    bazi_changes = _changes(bazi, start, end, BAZI_STEP)

    def state_at(instant: datetime) -> dict[str, str]:
        with SWISS_LOCK:
            return {**vedic(instant), **bazi(instant)}

    profile_time = _utc(zone, birth.raw_datetime.replace(tzinfo=None))
    changes = sorted(vedic_changes + bazi_changes, key=lambda change: change[0])
    edges = [start] + sorted({at for at, keys in changes if keys & set(SEGMENT_KEYS) and at < end}) + [end]
    segments = []
    for left, right in zip(edges, edges[1:]):
        state = state_at(left)
        segments.append({
            "start": _local_text(zone, left), "end": _local_text(zone, right),
            "minutes": round((right - left).total_seconds() / 60, 2),
            "lagna": state["lagna"], "d9_lagna": state["d9_lagna"], "moon_nakshatra": state["moon.nakshatra"],
            "pillars": {name: state[f"pillar.{name}"] for name in ("year", "month", "day", "hour")},
            # 命主当前填写的时间所在的段；落在区间外时没有任何段被标出。
            "contains_profile_time": left <= profile_time < right or profile_time == right == end,
        })
    first = state_at(start)
    unstable = {key for _, keys in changes for key in keys}
    return {
        "start": _local_text(zone, start),
        "end": _local_text(zone, end),
        "span_minutes": round((end - start).total_seconds() / 60, 2),
        "timezone": config.timezone,
        "profile_time": _local_text(zone, profile_time),
        "segments": segments,
        "stable": _stable_facts(first, unstable),
        "changes": [
            {"at": _local_text(zone, at), "facts": {key: [before[key], after[key]] for key in sorted(keys)}}
            for at, keys, before, after in (
                (at, keys, state_at(at - RESOLUTION), state_at(at)) for at, keys in changes
            )
        ],
        "method": {
            "boundary_resolution_seconds": int(RESOLUTION.total_seconds()),
            "vedic_sampling_minutes": int(VEDIC_STEP.total_seconds() // 60),
            "bazi_sampling_minutes": int(BAZI_STEP.total_seconds() // 60),
            "time_basis": "印占按出生地民用时间；八字按经度校正的真太阳时，与正式排盘相同",
        },
    }


def _stable_facts(state: dict[str, str], unstable: set[str]) -> dict[str, Any]:
    grahas: dict[str, dict[str, str]] = {}
    for key, value in state.items():
        if "." not in key or key.startswith("pillar.") or key in unstable:
            continue
        graha, fact = key.split(".")
        grahas.setdefault(graha, {})[fact] = value
    return {
        "lagna": None if "lagna" in unstable else state["lagna"],
        "d9_lagna": None if "d9_lagna" in unstable else state["d9_lagna"],
        "pillars": {name: state[f"pillar.{name}"] for name in ("year", "month", "day", "hour")
                    if f"pillar.{name}" not in unstable},
        "grahas": {graha: grahas.get(graha, {}) for graha in ids.GRAHAS},
    }


def _utc(zone, moment: datetime) -> datetime:
    import pytz
    try:
        return zone.localize(moment, is_dst=None).astimezone(dt_timezone.utc)
    except (pytz.AmbiguousTimeError, pytz.NonExistentTimeError) as exc:
        raise ValueError(f"校准时段的端点 {moment:%Y-%m-%d %H:%M} 在 {zone.zone} 的夏令时规则中不唯一或不存在") from exc


def _local_text(zone, instant: datetime) -> str:
    return instant.astimezone(zone).replace(tzinfo=None).isoformat(timespec="seconds")


def _cached(function: Callable[[datetime], dict[str, str]]) -> Callable[[datetime], dict[str, str]]:
    cache: dict[datetime, dict[str, str]] = {}

    def lookup(instant: datetime) -> dict[str, str]:
        if instant not in cache:
            cache[instant] = function(instant)
        return cache[instant]
    return lookup


def _changes(state: Callable[[datetime], dict[str, str]], start: datetime, end: datetime,
             step: timedelta) -> list[tuple[datetime, set[str]]]:
    """返回 (变化后状态开始成立的时刻, 变化的事实) 列表，时刻精确到 RESOLUTION。"""
    samples = [start]
    while samples[-1] + step < end:
        samples.append(samples[-1] + step)
    samples.append(end)
    found: list[tuple[datetime, set[str]]] = []
    for left, right in zip(samples, samples[1:]):
        _bisect(state, left, right, found)
    return found


def _bisect(state, left: datetime, right: datetime, found: list[tuple[datetime, set[str]]]) -> None:
    before, after = state(left), state(right)
    if before == after:
        return
    if right - left <= RESOLUTION:
        found.append((right, {key for key in after if before[key] != after[key]}))
        return
    middle = left + timedelta(seconds=round((right - left).total_seconds() / 2))
    _bisect(state, left, middle, found)
    _bisect(state, middle, right, found)
