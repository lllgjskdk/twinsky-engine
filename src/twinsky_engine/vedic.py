"""Dashaflow 印占引擎的 schema 适配层。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from . import ids
from .schema import BirthInput, VedicChart, VedicEngineConfig, vedic_available_scope
from .precision import birth_precision, allows_fact

PLANET_NAMES = {
    "Sun": "sun",
    "Moon": "moon",
    "Mars": "mars",
    "Mercury": "mercury",
    "Jupiter": "jupiter",
    "Venus": "venus",
    "Saturn": "saturn",
    "Rahu": "rahu",
    "Ketu": "ketu",
}
NAKSHATRA_NAMES = {
    "Purva Phalguni": "purvaphalguni",
    "Uttara Phalguni": "uttaraphalguni",
    "Purva Ashadha": "purvashadha",
    "Uttara Ashadha": "uttarashadha",
    "Purva Bhadrapada": "purvabhadrapada",
    "Uttara Bhadrapada": "uttarabhadrapada",
}
VARGA_LABELS = {
    "d1": "本命",
    "d2": "财富承接",
    "d3": "手足与行动",
    "d4": "家宅与资产",
    "d5": "名望与创造",
    "d6": "健康防范",
    "d7": "子女与养育",
    "d8": "变动与韧性",
    "d9": "婚姻与成熟",
    "d10": "事业",
    "d11": "收益与挑战",
    "d12": "父母与传承",
    "d16": "舒适与交通",
    "d20": "精神实践",
    "d24": "教育与学习",
    "d27": "力量与勇气",
    "d30": "逆境与防范",
    "d40": "母系传承",
    "d45": "父系与品格",
    "d60": "根源模式",
}
# Every division is checked placement by placement against JHora exports
# (local regression tests).
_DIRECT_JHORA_BASELINES = frozenset(ids.VARGAS)


def verified_strength_ratio(chart: VedicChart, graha: str) -> float | None:
    """只返回通过 JHora 回归的 Shadbala 力量比；未对齐时明确未知。"""
    metrics = chart.shadbala.get(graha, {})
    ratio = metrics.get("strength_ratio")
    if metrics.get("jhora_aligned") is not True or not isinstance(ratio, (int, float)):
        return None
    return float(ratio)


def varga_catalog() -> list[dict[str, str]]:
    """返回前端与测试共用的 20 盘目录，经典组与扩展组显式分离。"""
    from twinsky_engine._vendor.dashaflow.calculation_profile import VARGA_METHODS
    methods = dict(VARGA_METHODS)
    return [
        {
            "division": division,
            "method_id": methods[division],
            "formula_version": "1.0.0",
            "reference_profile_status": "JHORA8_DEFAULT",
            "label": VARGA_LABELS[division],
            "group": "classic" if division in ids.SHODASHAVARGAS else "extended",
            "baseline_status": (
                "jhora_direct"
                if division in _DIRECT_JHORA_BASELINES
                else "formula_profile_only"
            ),
        }
        for division in ids.VARGAS
    ]


# Saved profile settings that predate JHora-default parity. They were never a user
# choice (only defaults are offered online), so every chart is cast the current way.
LEGACY_SETTING_UPGRADES = {
    "karaka_scheme": {"seven": "eight"},
    "varga_profile": {"jhora_pvr_traditional_v1": "jhora8_default_v1"},
}


def upgrade_saved_settings(settings: dict[str, Any]) -> dict[str, Any]:
    """Map legacy saved engine settings onto the JHora-default ones."""
    return {key: LEGACY_SETTING_UPGRADES.get(key, {}).get(value, value) if isinstance(value, str) else value
            for key, value in settings.items()}


def default_engine_config(timezone: str) -> VedicEngineConfig:
    """构造使用本地 DE440 目录的默认配置；时区必须由调用方明确给出。"""
    from .fetch import default_ephemeris_path
    return VedicEngineConfig(
        timezone=timezone,
        ephe_path=default_ephemeris_path(),
    )


def cast(birth: BirthInput, config: VedicEngineConfig) -> VedicChart:
    """调用 vendored dashaflow 并映射为 ``VedicChart``。

    印占使用出生地民用标准时与经纬度，不使用八字的真太阳时；IANA 时区由
    ``config`` 明确提供，以便 pytz 按出生当年的夏令时规则换算 UTC。
    """
    scope = vedic_available_scope(birth.precision)
    calculation_config = _config_dict(config)
    if not scope:
        return VedicChart(
            birth=birth,
            available_scope=scope,
            degradation_reason="出生时间完全未知：印占输出已关闭",
            calculation_config=calculation_config,
        )

    _validate_engine_config(config)
    local_birth = _local_birth_time(birth, config)
    _verify_ephemeris(config)
    precision = birth_precision(birth)
    if not allows_fact(precision, "planet_sign"):
        return VedicChart(birth=birth, available_scope=set(), calculation_config=calculation_config,
                          degradation_reason="出生时间仅知时段且无明确区间：无法验证星座稳定性，未输出精确盘面事实")
    raw_chart = _cast_with_engine(birth, local_birth, config)
    calculation_config.update({
        "calculation_profile": raw_chart["metadata"]["calculation_profile"],
        "calculation_metadata": raw_chart["metadata"]["calculation_metadata"],
        "astronomy_context": raw_chart["metadata"]["astronomy_context"],
    })
    grahas = _map_grahas(raw_chart["planets"])

    if scope == {"grahas"}:
        return VedicChart(
            birth=birth,
            grahas=grahas,
            available_scope=scope,
            degradation_reason="出生时间仅知时段：已关闭 lagna、宫位、dasha 与分盘",
            calculation_config=calculation_config,
        )

    lagna = raw_chart["lagna"]
    chart = VedicChart(
        birth=birth,
        lagna_rasi=_rasi_name(lagna["sign"]),
        lagna_degree=float(lagna["degree"]),
        grahas=grahas,
        houses=_map_houses(raw_chart, lagna["sign"]),
        moon_nakshatra=_nakshatra_name(raw_chart["planets"]["Moon"]["nakshatra"]),
        dashas=_map_dashas(raw_chart["dashas"]),
        vargas=_map_vargas(raw_chart),
        karakas=_map_karakas(raw_chart["jaimini_karakas"]),
        ashtakavarga=_map_ashtakavarga(raw_chart["ashtakavarga"]),
        # 六力单独通过 build_strength_graph(chart) 返回，避免和旧计算混用。
        shadbala={},
        avasthas=_map_planet_metrics(raw_chart["avasthas"]),
        available_scope=scope,
        calculation_config=calculation_config,
    )
    from .yoga import evaluate_yogas
    chart.yogas = [result.to_dict() for result in evaluate_yogas(chart)[0]]
    return chart


def transit_snapshot(chart: VedicChart, on_date: date) -> dict[str, Any]:
    from twinsky_engine._vendor.dashaflow.swiss_state import SWISS_LOCK
    with SWISS_LOCK:
        return _transit_snapshot(chart, on_date)


def _transit_snapshot(chart: VedicChart, on_date: date) -> dict[str, Any]:
    """按命主当地正午计算一日 Gochara 行运快照。

    行运沿用本命盘冻结的 True Citra、交点类型和 JPL DE440 配置；
    宫位分别从本命上升与本命月亮整宫顺数。它是日期快照，不冒充整月固定状态。
    """
    if not chart.lagna_rasi or "moon" not in chart.grahas:
        raise ValueError("出生时间精度不足，无法计算带本命宫位的吠陀行运")
    config = _chart_engine_config(chart)
    _validate_engine_config(config)
    _verify_ephemeris(config)
    try:
        import pytz
        from twinsky_engine._vendor.dashaflow.constants import ZODIAC_SIGNS
    except ModuleNotFoundError as exc:
        raise RuntimeError("缺少吠陀行运计算依赖") from exc

    timezone = pytz.timezone(config.timezone)
    local_noon = timezone.localize(datetime(on_date.year, on_date.month, on_date.day, 12))
    from twinsky_engine._vendor.dashaflow.astronomy import julian_day, planetary_positions
    from twinsky_engine._vendor.dashaflow.calculation_profile import CalculationProfile
    positions = planetary_positions(julian_day(local_noon), CalculationProfile(config.node_type,
                                    config.karaka_scheme, config.varga_profile), config.ephe_path,
                                    config.require_swiss_ephemeris)
    lagna_index = ids.RASIS.index(chart.lagna_rasi)
    moon_index = ids.RASIS.index(str(chart.grahas["moon"]["rasi"]))
    sav = chart.ashtakavarga.get("sarvashtakavarga", {})
    planets: dict[str, dict[str, Any]] = {}
    for position in positions:
        graha = _planet_name(position.planet)
        planets[graha] = _transit_position(
            graha,
            position.sidereal_longitude,
            position.longitude_speed,
            lagna_index=lagna_index,
            moon_index=moon_index,
            sav=sav,
            zodiac_signs=ZODIAC_SIGNS,
            nakshatra={"name": position.nakshatra, "pada": position.pada},
            on_date=on_date,
        )
    return {
        "date": on_date.isoformat(),
        "timezone": config.timezone,
        "reference_time": "12:00",
        "ayanamsa": config.ayanamsa,
        "planets": planets,
        "effective_flags": {p.planet: p.effective_flags for p in positions},
    }


def _chart_engine_config(chart: VedicChart) -> VedicEngineConfig:
    raw = upgrade_saved_settings(chart.calculation_config)
    timezone = raw.get("timezone")
    ephe_path = raw.get("ephe_path")
    if not isinstance(timezone, str) or not timezone:
        raise ValueError("本命盘未冻结 IANA 时区，拒绝计算吠陀行运")
    if not isinstance(ephe_path, str) or not ephe_path:
        raise ValueError("本命盘未冻结 JPL DE440 路径，拒绝计算吠陀行运")
    from .fetch import default_ephemeris_path
    return VedicEngineConfig(
        timezone=timezone,
        ephe_path=ephe_path,
        ayanamsa=str(raw.get("ayanamsa", "true_citra")),
        node_type=str(raw.get("node_type", "true_node")),
        karaka_scheme=str(raw.get("karaka_scheme", "eight")),
        varga_profile=str(raw.get("varga_profile", "jhora8_default_v1")),
        require_swiss_ephemeris=bool(raw.get("require_swiss_ephemeris", True)),
    )


def _transit_position(
    graha: str,
    longitude: float,
    speed: float,
    *,
    lagna_index: int,
    moon_index: int,
    sav: dict[str, Any],
    zodiac_signs: list[str],
    nakshatra: dict[str, Any],
    on_date: date,
) -> dict[str, Any]:
    sign_index = int(longitude / 30) % 12
    rasi = ids.RASIS[sign_index]
    return {
        "id": ids.vd_transit(on_date.isoformat(), graha),
        "rasi": rasi,
        "degree": longitude % 30,
        "nakshatra": _nakshatra_name(str(nakshatra["name"])),
        "pada": int(nakshatra["pada"]),
        "retrograde": graha in {"rahu", "ketu"} or (
            graha not in {"sun", "moon"} and speed < 0
        ),
        "house_from_lagna": (sign_index - lagna_index) % 12 + 1,
        "house_from_moon": (sign_index - moon_index) % 12 + 1,
        "sav_points": int(sav.get(zodiac_signs[sign_index].lower(), 0)),
    }


def _validate_engine_config(config: VedicEngineConfig) -> None:
    """拒绝与 JHora 回归基线不一致的引擎参数。"""
    if config.ayanamsa != "true_citra":
        raise ValueError(f"ayanamsa 必须为 true_citra，收到 {config.ayanamsa!r}")
    if config.node_type not in {"true_node", "mean_node"}:
        raise ValueError(f"node_type 须为 true_node 或 mean_node，收到 {config.node_type!r}")
    if config.karaka_scheme not in {"seven", "eight"}:
        raise ValueError(f"karaka_scheme 须为 seven 或 eight，收到 {config.karaka_scheme!r}")
    if config.varga_profile not in {"jhora8_default_v1", "jhora8_traditional_v1"}:
        raise ValueError(
            "varga_profile 须为 jhora8_default_v1 或 jhora8_traditional_v1，"
            f"收到 {config.varga_profile!r}"
        )
    if not config.timezone:
        raise ValueError("印占计算必须提供 IANA 时区，不能仅使用固定 tz_offset")


def _local_birth_time(birth: BirthInput, config: VedicEngineConfig) -> datetime:
    """以 IANA 时区本地化出生时刻，并校验输入的 UTC 偏移未失配。"""
    try:
        import pytz
    except ModuleNotFoundError as exc:
        raise RuntimeError("缺少 pytz，无法处理历史夏令时") from exc

    timezone = pytz.timezone(config.timezone)
    raw = birth.raw_datetime
    try:
        local = timezone.localize(raw, is_dst=None) if raw.tzinfo is None else raw.astimezone(timezone)
    except (pytz.AmbiguousTimeError, pytz.NonExistentTimeError) as exc:
        raise ValueError(f"出生时刻在 {config.timezone} 的夏令时规则中不唯一或不存在") from exc
    offset = local.utcoffset()
    if offset is None or abs(offset.total_seconds() / 3_600 - birth.tz_offset) > 1e-9:
        raise ValueError(
            f"BirthInput.tz_offset={birth.tz_offset} 与 {config.timezone} 在出生时刻的实际偏移不一致"
        )
    return local


def _verify_ephemeris(config: VedicEngineConfig) -> None:
    """文件预检；实际日期逐星 effective flags 由 canonical transaction 验证。"""
    try:
        from twinsky_engine import ephemeris
    except ModuleNotFoundError as exc:
        raise RuntimeError("缺少 skyfield，无法执行印占排盘") from exc
    if not ephemeris.ephemeris_file(config.ephe_path).is_file():
        raise FileNotFoundError(f"未找到 JPL 星历文件 {ephemeris.EPHEMERIS_FILE}：{config.ephe_path}")

    # File presence is only a preflight. Actual-date per-body flags are checked
    # in the canonical transaction; do not calculate an unrelated J2000 Sun.


def _cast_with_engine(
    birth: BirthInput,
    local_birth: datetime,
    config: VedicEngineConfig,
) -> dict[str, Any]:
    """调用 vendored 引擎；查询日固定为出生日期以保证 dasha 输出可复现。"""
    try:
        from twinsky_engine._vendor.dashaflow import cast_chart
    except ModuleNotFoundError as exc:
        raise RuntimeError("vendored dashaflow 或其依赖不可用") from exc
    return cast_chart(
        local_birth.strftime("%Y-%m-%d"),
        local_birth.strftime("%H:%M:%S.%f"),
        birth.lat,
        birth.lng,
        config.timezone,
        query_date=local_birth.strftime("%Y-%m-%d"),
        ephe_path=config.ephe_path,
        node_type=config.node_type,
        karaka_scheme=config.karaka_scheme,
        varga_profile=config.varga_profile,
        local_datetime=local_birth,
        birth_precision=birth_precision(birth).value,
        require_swiss_ephemeris=config.require_swiss_ephemeris,
    )


def _map_grahas(planets: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """将 dashaflow 英文全称转换为 ids 约定的短名与位置 ID。"""
    return {
        _planet_name(full_name): {
            "id": ids.vd_graha(_planet_name(full_name)),
            "rasi": _rasi_name(data["sign"]),
            "rasi_id": ids.vd_rasi(_rasi_name(data["sign"])),
            "degree": float(data["degree"]),
            "house": int(data["house"]),
            "nakshatra": _nakshatra_name(data["nakshatra"]),
            "nakshatra_id": ids.vd_nak(_nakshatra_name(data["nakshatra"])),
            "pada": int(data["pada"]),
            "retrograde": bool(data["is_retrograde"]),
            "combust": data.get("is_combust"),
            "dignity": data["dignity"],
            "aspects": [_rasi_name(rasi) for rasi in data.get("aspects", [])],
        }
        for full_name, data in planets.items()
    }


def _map_houses(raw_chart: dict[str, Any], lagna_rasi: str) -> dict[int, dict[str, Any]]:
    """以整宫制由 lagna 顺数十二星座，并标注宫主与落宫行星。"""
    from twinsky_engine._vendor.dashaflow.constants import SIGN_LORDS, ZODIAC_SIGNS

    lagna_index = ZODIAC_SIGNS.index(lagna_rasi)
    result: dict[int, dict[str, Any]] = {}
    for number in range(1, 13):
        full_rasi = ZODIAC_SIGNS[(lagna_index + number - 1) % len(ZODIAC_SIGNS)]
        rasi = _rasi_name(full_rasi)
        lord = _planet_name(SIGN_LORDS[full_rasi])
        residents = [
            ids.vd_graha(_planet_name(full_name))
            for full_name, planet in raw_chart["planets"].items()
            if int(planet["house"]) == number
        ]
        result[number] = {
            "id": ids.vd_house(number),
            "rasi": rasi,
            "rasi_id": ids.vd_rasi(rasi),
            "lord": lord,
            "lord_id": ids.vd_graha(lord),
            "grahas": residents,
        }
    return result


def _map_dashas(raw_dashas: dict[str, Any]) -> list[dict[str, Any]]:
    """Project the canonical tree; never reconstruct children from display dates."""
    return [_dasha_entry(period, "mahadasha", ()) for period in raw_dashas.get("timeline", [])]


def _dasha_entry(period: dict[str, Any], level: str, parents: tuple[str, ...]) -> dict[str, Any]:
    """Retain UI highlight IDs separately from unique, absolute period identities."""
    import pytz
    lord = _planet_name(period["planet"])
    zone = pytz.timezone(period["display_timezone"])
    next_level = {"mahadasha": "antardasha", "antardasha": "pratyantardasha"}.get(level)
    return {
        **{key: value for key, value in period.items() if key not in {"subperiods", "start", "end"}},
        "id": ids.vd_dasha(*parents, lord),
        "level": level,
        "lord": lord,
        "start": datetime.fromisoformat(period["start_exact"]).astimezone(zone).replace(tzinfo=None),
        "end": datetime.fromisoformat(period["end_exact"]).astimezone(zone).replace(tzinfo=None),
        "subperiods": [_dasha_entry(child, next_level, (*parents, lord)) for child in period.get("subperiods", [])],
    }


def _map_vargas(raw_chart: dict[str, Any]) -> dict[str, Any]:
    """映射 19 张分盘，并为上升、宫位、星座与九曜固化独立 ID。"""
    from twinsky_engine._vendor.dashaflow.constants import SIGN_LORDS, ZODIAC_SIGNS
    from twinsky_engine._vendor.dashaflow.vedic_calculator import get_vedic_aspects

    result: dict[str, Any] = {}
    for division in ids.VARGAS[1:]:
        sign_key = f"{division}_sign"
        lagna_rasi = _rasi_name(raw_chart["lagna"][sign_key])
        lagna_index = ZODIAC_SIGNS.index(raw_chart["lagna"][sign_key])
        grahas: dict[str, dict[str, Any]] = {}
        for full_name, data in raw_chart["planets"].items():
            graha = _planet_name(full_name)
            full_rasi = data[sign_key]
            rasi = _rasi_name(full_rasi)
            house = (ZODIAC_SIGNS.index(full_rasi) - lagna_index) % 12 + 1
            grahas[graha] = {
                "id": ids.vd_graha(graha, division),
                "rasi": rasi,
                "rasi_id": ids.vd_rasi(rasi, division),
                "house": house,
                "house_id": ids.vd_house(house, division),
                "dignity": _varga_dignity(full_name, full_rasi),
                "aspects": [
                    _rasi_name(rasi)
                    for rasi in get_vedic_aspects(
                        full_name,
                        ZODIAC_SIGNS.index(full_rasi),
                    )
                ],
            }
        houses: dict[int, dict[str, Any]] = {}
        for number in range(1, 13):
            rasi = _rasi_name(ZODIAC_SIGNS[(lagna_index + number - 1) % 12])
            lord = _planet_name(SIGN_LORDS[ZODIAC_SIGNS[(lagna_index + number - 1) % 12]])
            houses[number] = {
                "id": ids.vd_house(number, division),
                "rasi": rasi,
                "rasi_id": ids.vd_rasi(rasi, division),
                "lord": lord,
                "lord_id": ids.vd_graha(lord, division),
                "grahas": [
                    data["id"] for data in grahas.values() if data["house"] == number
                ],
            }
        result[division] = {
            "division": division,
            **raw_chart["metadata"]["calculation_profile"]["varga_methods"][division],
            "lagna": {
                "id": ids.vd_lagna(division),
                "rasi": lagna_rasi,
                "rasi_id": ids.vd_rasi(lagna_rasi, division),
                "house_id": ids.vd_house(1, division),
            },
            "grahas": grahas,
            "houses": houses,
        }
    return result


def _varga_dignity(planet: str, rasi: str) -> str:
    """按分盘星座判定庙旺陷；分盘不伪造依赖精确度数的本初宫区间。"""
    from twinsky_engine._vendor.dashaflow.constants import (
        DEBILITATION,
        EXALTATION,
        NATURAL_ENEMIES,
        NATURAL_FRIENDS,
        OWN_SIGNS,
        SIGN_LORDS,
    )

    if EXALTATION.get(planet, (None,))[0] == rasi:
        return "exalted"
    if DEBILITATION.get(planet, (None,))[0] == rasi:
        return "debilitated"
    if rasi in OWN_SIGNS.get(planet, ()):
        return "own_sign"
    if planet in {"Rahu", "Ketu"}:
        return "neutral"
    lord = SIGN_LORDS[rasi]
    if lord in NATURAL_FRIENDS.get(planet, ()):
        return "friend"
    if lord in NATURAL_ENEMIES.get(planet, ()):
        return "enemy"
    return "neutral"


def _map_karakas(raw_karakas: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """固化 Jaimini Chara Karaka，行星名称与盘面 ID 均转为项目约定。"""
    result: dict[str, dict[str, Any]] = {}
    for name, data in raw_karakas.items():
        graha = _planet_name(data["planet"])
        result[name] = {
            "graha": graha,
            "id": ids.vd_graha(graha),
            "degree": float(data["degree"]),
            "rasi": _rasi_name(data["sign"]),
            "house": int(data["house"]),
            "d9_rasi": _rasi_name(data["d9_sign"]),
        }
    return result


def _map_ashtakavarga(raw_ashtakavarga: dict[str, Any]) -> dict[str, Any]:
    """映射 SAV；宫位对应星座仍保留可由 houses 查回的盘面 ID。"""
    sav = raw_ashtakavarga.get("sarvashtakavarga", {})
    return {
        "sarvashtakavarga": {
            _rasi_name(full_rasi): int(points)
            for full_rasi, points in sav.items()
        },
        "total_bindus": int(raw_ashtakavarga.get("total_bindus", 0)),
    }


def _map_planet_metrics(raw_metrics: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """将上游强度、状态指标附回对应九曜，并为分析层提供稳定 ID。"""
    result: dict[str, dict[str, Any]] = {}
    for full_name, metrics in raw_metrics.items():
        graha = _planet_name(full_name)
        result[graha] = {"id": ids.vd_graha(graha), **metrics}
    return result


def _config_dict(config: VedicEngineConfig) -> dict[str, Any]:
    """显式返回影响 JHora 对齐的所有引擎参数。"""
    return {
        "timezone": config.timezone,
        "ephe_path": config.ephe_path,
        "ayanamsa": config.ayanamsa,
        "node_type": config.node_type,
        "karaka_scheme": config.karaka_scheme,
        "varga_profile": config.varga_profile,
        "require_swiss_ephemeris": config.require_swiss_ephemeris,
    }


def _planet_name(value: str) -> str:
    """将 dashaflow 行星英文全称转成 ids 使用的短名。"""
    try:
        return PLANET_NAMES[value]
    except KeyError as exc:
        raise ValueError(f"未知 dashaflow 行星名：{value!r}") from exc


def _rasi_name(value: str) -> str:
    """将英文星座全称转成 ids 使用的小写短名。"""
    return value.lower()


def _nakshatra_name(value: str) -> str:
    """将英文宿名规范化为 ids 使用的小写无空格名称。"""
    return NAKSHATRA_NAMES.get(value, value.lower().replace(" ", ""))
