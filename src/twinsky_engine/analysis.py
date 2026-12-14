"""双盘分析的服务端入口。

排盘与分析分离：本模块只缓存一次排盘结果，再调维度规则；不调用 LLM。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

from twinsky_engine.dimensions import DIMENSIONS, VARGA_POLICIES

from . import ids
from .bazi import _grid_unavailable_reason
from .bazi import analyze as analyze_bazi
from .bazi import cast as cast_bazi
from .bazi import populate_shi_shen
from .schema import (
    BlindArm,
    BirthInput,
    ChartBundle,
    Confidence,
    CrossStatus,
    CrossValidation,
    DeepInsight,
    DimensionResult,
    Evidence,
    EventDirection,
    ForecastWindow,
    GeJuResolutionStatus,
    System,
    VedicEngineConfig,
    XiangShenResolutionStatus,
    ZiShiRule,
)
from .vedic import cast as cast_vedic

DimensionAnalyzer = Callable[[ChartBundle], CrossValidation]

REASONING_MODES = frozenset({"bazi", "vedic", "dual"})
REASONING_MODE_LABELS = {
    "bazi": "只看八字",
    "vedic": "只看吠陀",
    "dual": "双盘合参",
}


def normalize_reasoning_mode(value: object) -> str:
    """校验用户选择的推理模式；旧客户端默认使用双盘合参。"""
    mode = "dual" if value is None else str(value).strip().lower()
    if mode not in REASONING_MODES:
        raise ValueError("reasoning_mode 必须是 bazi、vedic 或 dual")
    return mode


def reasoning_mode_from_validations(validations: list[CrossValidation]) -> str:
    """从公开证据反推实际参与体系，防止单盘被文案包装成双盘。"""
    systems = {
        system
        for item in validations
        for system, refs in item.highlight.items()
        if refs
    }
    if systems == {System.BAZI.value}:
        return "bazi"
    if systems == {System.VEDIC.value}:
        return "vedic"
    return "dual"


def select_reasoning_validations(
    validations: list[CrossValidation],
    mode: str,
) -> list[CrossValidation]:
    """只让所选体系的结论与证据进入后续报告。"""
    mode = normalize_reasoning_mode(mode)
    if mode == "dual":
        return validations
    selected_system = System.BAZI if mode == "bazi" else System.VEDIC
    label = REASONING_MODE_LABELS[mode]
    selected: list[CrossValidation] = []
    for item in validations:
        result = item.bazi if mode == "bazi" else item.vedic
        if result is None or not result.evidence:
            raise ValueError(f"{item.dimension} 当前没有可用于{label}的盘面证据")
        inactive_system = System.VEDIC if mode == "bazi" else System.BAZI
        inactive = DimensionResult(
            dimension=item.dimension,
            system=inactive_system,
            verdict="本轮未启用",
            score=0.0,
            confidence=result.confidence,
            evidence=[],
        )
        evidence = [
            *result.evidence,
            *(entry for entry in item.evidence if entry.system is selected_system),
        ]
        selected.append(CrossValidation(
            dimension=item.dimension,
            status=CrossStatus.RECONCILED,
            note=f"本轮按{label}回答，不借用另一套体系补强结论。",
            bazi=result if mode == "bazi" else inactive,
            vedic=inactive if mode == "bazi" else result,
            resolution=result.verdict,
            conditions=[f"这是{label}结论，不作双盘确认。"],
            evidence=_deduplicate_evidence(evidence),
        ))
    return selected


def select_reasoning_insights(insights: list[DeepInsight], mode: str) -> list[DeepInsight]:
    """单盘模式只保留完全由该体系独立支撑的深层洞察。"""
    mode = normalize_reasoning_mode(mode)
    if mode == "dual":
        return insights
    selected_system = System.BAZI if mode == "bazi" else System.VEDIC
    return [
        item for item in insights
        if item.evidence and all(entry.system is selected_system for entry in item.evidence)
    ]


def select_reasoning_forecast(
    windows: list[ForecastWindow],
    mode: str,
) -> list[ForecastWindow]:
    """将双盘时间计算投影为所选单盘的独立触发与独立证据。"""
    mode = normalize_reasoning_mode(mode)
    if mode == "dual":
        return windows
    selected_system = System.BAZI if mode == "bazi" else System.VEDIC
    selected_arm = BlindArm.BAZI_ONLY if mode == "bazi" else BlindArm.VEDIC_ONLY
    label = REASONING_MODE_LABELS[mode]
    direction_labels = {
        EventDirection.EXPANSION: "扩张／进入",
        EventDirection.CONSOLIDATION: "巩固／沉淀",
        EventDirection.PRESSURE: "压力／筛选",
        EventDirection.TRANSITION: "转折／重组",
        EventDirection.UNDETERMINED: "暂不排序",
    }
    projected: list[ForecastWindow] = []
    for window in windows:
        evidence = [entry for entry in window.evidence if entry.system is selected_system]
        if not evidence:
            continue
        original_systems = {entry.system for entry in window.evidence}
        triggered = (
            bool(window.arm_predictions.get(selected_arm.value))
            if window.arm_predictions else window.triggered
        )
        verdict = window.verdict
        if original_systems != {selected_system}:
            theme = DIMENSIONS[window.dimension].spec.label
            verdict = (
                f"{label}在该阶段形成{theme}观察信号，方向偏{direction_labels[window.direction]}；"
                "需结合现实选择核验，不作双盘确认。"
                if triggered else
                f"{label}在该阶段只形成{theme}背景线索，未达到单盘事件门槛；不作双盘确认。"
            )
        confidence = (
            Confidence.MEDIUM
            if triggered and window.confidence is Confidence.HIGH else window.confidence
        )
        projected.append(replace(
            window,
            verdict=verdict,
            confidence=confidence,
            evidence=evidence,
            triggered=triggered,
            history_calibration=None,
            rule_signal=window.rule_signal if mode == "vedic" else None,
            arm_predictions={
                BlindArm.ANY_SIGNAL.value: triggered,
                BlindArm.BAZI_ONLY.value: triggered and mode == "bazi",
                BlindArm.VEDIC_ONLY.value: triggered and mode == "vedic",
                BlindArm.CROSS_SYSTEM.value: False,
            },
        ))
    return projected


def _deduplicate_evidence(items: list[Evidence]) -> list[Evidence]:
    """按内容保持证据顺序去重。"""
    seen: set[tuple[object, ...]] = set()
    result = []
    for item in items:
        key = (item.system, item.claim, tuple(item.refs), item.source)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def cast_bundle(
    birth: BirthInput,
    zishi_rule: ZiShiRule,
    vedic_config: VedicEngineConfig,
    *,
    dayun_steps: int = 10,
    liunian_year_range: tuple[int, int] | None = None,
) -> ChartBundle:
    """只排一次双盘。

    格局规则已覆盖时写入完整格局元数据；尚未覆盖的盘不阻断其他维度，但必须
    显式保存降级原因，不能把月令司令伪装成格神或相神。
    """
    bazi = cast_bazi(
        birth,
        zishi_rule,
        include_analysis=False,
        dayun_steps=dayun_steps,
        liunian_year_range=liunian_year_range,
    )
    populate_shi_shen(bazi)
    try:
        analyze_bazi(bazi)
    except NotImplementedError as exc:
        bazi.ge_ju = None
        bazi.ge_ju_status = None
        bazi.ge_ju_clarity = None
        bazi.ge_ju_god = None
        bazi.ge_ju_yong_shen = None
        bazi.xiang_shen = None
        bazi.ge_ju_resolution_status = GeJuResolutionStatus.RULE_UNAVAILABLE
        bazi.xiang_shen_resolution_status = XiangShenResolutionStatus.UNRESOLVED
        bazi.ge_ju_unavailable_reason = _grid_unavailable_reason(exc)
    vedic = cast_vedic(birth, vedic_config)
    return ChartBundle(bazi=bazi, vedic=vedic)


def analyze_bundle(bundle: ChartBundle, dimensions: tuple[str, ...]) -> list[CrossValidation]:
    """按注册表运行指定维度，未知维度立即拒绝，避免静默降级。"""
    results: list[CrossValidation] = []
    for dimension in dimensions:
        try:
            registered = DIMENSIONS[dimension]
        except KeyError as exc:
            raise ValueError(f"未注册的分析维度：{dimension!r}") from exc
        analyzer: DimensionAnalyzer = registered.analyzer
        result = analyzer(bundle)
        _validate_varga_hierarchy(result, registered.spec.detail_vargas)
        results.append(result)
    return results


def _validate_varga_hierarchy(
    result: CrossValidation,
    allowed_vargas: tuple[str, ...],
) -> None:
    """分盘证据必须属于当前主题，且不得越过 D1 单独立案。"""
    if result.vedic is None:
        return
    varga_ids = {
        division: {
            ids.vd_lagna(division),
            *(ids.vd_house(number, division) for number in range(1, 13)),
            *(ids.vd_graha(name, division) for name in ids.GRAHAS),
            *(ids.vd_rasi(name, division) for name in ids.RASIS),
        }
        for division in VARGA_POLICIES
        if division in ids.VARGAS and division != "d1"
    }
    vedic_evidence = [
        *result.vedic.evidence,
        *(item for item in result.evidence if item.system.value == "vedic"),
    ]
    used = {
        division
        for division, element_ids in varga_ids.items()
        if any(ref in element_ids for evidence in vedic_evidence for ref in evidence.refs)
    }
    # D9 是全主题强度确认层；其余分盘必须在维度注册表中显式列出。
    unexpected = used - {*allowed_vargas, "d9"}
    if unexpected:
        raise ValueError(f"{result.dimension} 使用了未注册的主题分盘：{sorted(unexpected)}")
    if not used:
        return
    d1_ids = {
        ids.vd_lagna(),
        *(ids.vd_house(number) for number in range(1, 13)),
        *(ids.vd_graha(name) for name in ids.GRAHAS),
    }
    has_d1_support = any(
        ref in d1_ids
        for evidence in vedic_evidence
        for ref in evidence.refs
    )
    if any(VARGA_POLICIES[item].requires_d1_support for item in used) and not has_d1_support:
        raise ValueError(f"{result.dimension} 分盘证据缺少 D1 本命根据")
