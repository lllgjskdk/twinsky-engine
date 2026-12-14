"""确定性的历史流年共振与事件校验。

历史事件只能检验既有时间信号、影响后续叙述的置信度，绝不可修改出生时间或重排盘。
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime

from twinsky_engine.dimensions import dimension_spec

from . import constants, ids
from .forecast import (
    development_windows,
    event_direction_label,
    event_form_label,
    relationship_event_is_trigger,
    relationship_bazi_is_trigger,
    relationship_dasha_roles,
)
from .schema import (
    ChartBundle,
    Confidence,
    EventDirection,
    EventForm,
    ForecastWindow,
    HistoryValidation,
    LifeEvent,
    ResonanceResult,
)


def relationship_resonance(bundle: ChartBundle, year: int) -> ResonanceResult:
    """评估某年配偶星／夫妻宫与印占关系 dasha 是否同时被引动。"""
    bazi_cycle = next((item for item in bundle.bazi.liu_nian if item.year == year), None)
    if bazi_cycle is None:
        raise ValueError(f"流年范围未包含 {year}；请在 cast_bundle 时传入该年份")

    spouse_gods = dimension_spec("relationship").history_gods_for(bundle.bazi.birth.gender)
    cycle_gods = [bazi_cycle.stem_ten_god, *bazi_cycle.branch_ten_gods]
    spouse_god = next((item for item in cycle_gods if item in spouse_gods), None)
    spouse_star_exposed = (
        spouse_god is not None
        and bazi_cycle.stem_ten_god == spouse_god
    )
    branch_relation = constants.branch_relation(
        bazi_cycle.branch,
        bundle.bazi.branches["day"],
    )
    bazi_context = spouse_god is not None or branch_relation is not None
    bazi_active = relationship_bazi_is_trigger(spouse_god, branch_relation)
    bazi_refs = [bazi_cycle.id]
    if spouse_god is not None:
        bazi_refs.append(ids.bz_stem("day"))
    if branch_relation is not None:
        bazi_refs.append(ids.bz_branch("day"))
    if not bazi_context:
        bazi_refs.append(ids.bz_stem("day"))
    vedic_periods = _relationship_dasha_periods(bundle, year)
    vedic_refs = [item["id"] for item in vedic_periods]
    if vedic_periods:
        vedic_refs.append(ids.vd_house(7))
        vedic_refs.extend(ids.vd_graha(str(item["lord"])) for item in vedic_periods)
    vedic_roles = tuple(
        role
        for period in vedic_periods
        for role in relationship_dasha_roles(bundle, period)
    )
    # 历史校验必须与未来窗口使用同一事件门槛：八字通常需同时命中配偶星
    # 与夫妻宫；只有天干透出的配偶星再叠加去重后的吠陀双职责，才走窄桥接
    # 路径。单一背景信号仍只能保留为待核验上下文。
    resonant = any(
        relationship_event_is_trigger(
            spouse_god,
            branch_relation,
            relationship_dasha_roles(bundle, period),
            spouse_star_exposed=spouse_star_exposed,
        )
        for period in vedic_periods
    )
    vedic_active = bool(vedic_roles)
    bazi_signal = "配偶星与夫妻宫双重"
    if resonant:
        note = (
            "八字天干透出的配偶星与吠陀去重后的双关系职责同年参与，形成双盘关系候选。"
            if spouse_star_exposed and branch_relation is None
            else
            "八字配偶星／夫妻宫时点因素与吠陀第七宫主或 Darakaraka 次运同年参与，形成双盘关系候选。"
        )
    elif bazi_active:
        note = f"八字流年出现{bazi_signal}触发，印占第七宫相关 dasha 未在同年重合。"
    elif vedic_periods:
        note = "印占次运主星直接承担第七宫主或 Darakaraka 职责，八字未出现配偶星或夫妻宫时点因素。"
    elif bazi_context:
        note = "八字仅出现配偶星或夫妻宫单一背景信号，不计为关系事件触发。"
    else:
        note = "两套系统在该年均未命中当前已实现的关系触发规则。"
    return ResonanceResult(
        dimension="relationship",
        year=year,
        resonant=resonant,
        note=note,
        bazi_period={
            "id": bazi_cycle.id,
            "pillar": bazi_cycle.pillar,
            "stem_ten_god": bazi_cycle.stem_ten_god,
            "spouse_god": spouse_god,
            "spouse_star_exposed": spouse_star_exposed,
            "spouse_palace_relation": branch_relation,
            "context_present": bazi_context,
            "triggered": bazi_active,
        },
        vedic_period={
            "periods": [
                {"id": item["id"], "level": item["level"], "lord": item["lord"]}
                for item in vedic_periods
            ],
            "triggered": vedic_active,
            "cross_triggered": resonant,
        },
        highlight={"bazi": bazi_refs, "vedic": list(dict.fromkeys(vedic_refs))},
    )


def validate_history(
    bundle: ChartBundle,
    events: list[LifeEvent],
) -> list[HistoryValidation]:
    """将用户确认事件与对应年份的规则信号对照，保留命中与未命中两种结果。"""
    validations: list[HistoryValidation] = []
    for event in events:
        resonance = (
            relationship_resonance(bundle, event.occurred_on.year)
            if event.dimension == "relationship"
            else dimension_resonance(bundle, event.dimension, event.occurred_on.year)
        )
        matched = resonance.resonant
        predicted_direction, predicted_forms = _historical_shape_signal(
            bundle, event.dimension, event.occurred_on.year,
        )
        direction_matched = (
            event.direction is predicted_direction
            if event.direction is not EventDirection.UNDETERMINED
            and predicted_direction is not EventDirection.UNDETERMINED
            else None
        )
        event_form_overlap = (
            bool(set(event.event_forms) & set(predicted_forms))
            if event.event_forms and predicted_forms
            else None
        )
        detail = _shape_validation_note(
            event,
            predicted_direction=predicted_direction,
            direction_matched=direction_matched,
            predicted_forms=predicted_forms,
            event_form_overlap=event_form_overlap,
        )
        validations.append(HistoryValidation(
            event=event,
            resonance=resonance,
            matched=matched,
            note=(
                "该事件与两盘同年触发相符，可作为后续同类时间判断的已验证上下文。"
                if matched
                else "该事件未与当前规则的同年共振相符；保留为反例，不调整出生时间或盘面。"
            ) + detail,
            predicted_direction=predicted_direction,
            direction_matched=direction_matched,
            predicted_event_forms=predicted_forms,
            event_form_overlap=event_form_overlap,
        ))
    return validations


def calibrate_forecast_with_history(
    forecast: list[ForecastWindow],
    history: list[HistoryValidation],
) -> list[ForecastWindow]:
    """用同维度已确认经历保守校准未来叙述，不改变窗口证据或盘面。"""
    grouped: dict[str, list[HistoryValidation]] = {}
    for validation in history:
        grouped.setdefault(validation.event.dimension, []).append(validation)

    calibrated: list[ForecastWindow] = []
    for window in forecast:
        validations = grouped.get(window.dimension, [])
        if not validations:
            calibrated.append(window)
            continue
        hits = sum(item.matched for item in validations)
        misses = len(validations) - hits
        shape_misses = sum(
            item.direction_matched is False or item.event_form_overlap is False
            for item in validations
        )
        if misses or shape_misses:
            shape_note = (
                f"，另有 {shape_misses} 条方向或事件形态未命中"
                if shape_misses else ""
            )
            note = (
                f"同维度已确认经历中，既有年份主题命中 {hits} 条、未命中 {misses} 条"
                f"{shape_note}；"
                "反例已保留，因此本窗口按低置信度呈现。"
            )
            calibrated.append(replace(
                window,
                confidence=Confidence.LOW,
                history_calibration=note,
            ))
        else:
            note = (
                f"同维度已有 {hits} 条已确认经历与既有双盘时间规则同年共振；"
                "它只作为支持性上下文，不把未来事件写成必然。"
            )
            calibrated.append(replace(window, history_calibration=note))
    return calibrated


def _historical_shape_signal(
    bundle: ChartBundle,
    dimension: str,
    year: int,
) -> tuple[EventDirection, list[EventForm]]:
    """汇总该年已触发窗口的方向与形态，和盲测评分保持同一口径。"""
    year_start = datetime(year, 1, 1)
    year_end = datetime(year + 1, 1, 1)
    windows = [
        item for item in development_windows(
            bundle, year, year, dimensions=(dimension,),
        )
        if item.triggered and item.start < year_end and item.end > year_start
    ]
    directions = list(dict.fromkeys(
        item.direction
        for item in windows
        if item.direction is not EventDirection.UNDETERMINED
    ))
    direction = (
        directions[0]
        if len(directions) == 1
        else EventDirection.TRANSITION
        if directions
        else EventDirection.UNDETERMINED
    )
    forms = list(dict.fromkeys(
        form for item in windows for form in item.event_forms
    ))
    return direction, forms


def _shape_validation_note(
    event: LifeEvent,
    *,
    predicted_direction: EventDirection,
    direction_matched: bool | None,
    predicted_forms: list[EventForm],
    event_form_overlap: bool | None,
) -> str:
    """公开独立的方向与形态核验，不把年份命中冒充事件翻译命中。"""
    parts: list[str] = []
    if direction_matched is not None:
        parts.append(
            "已确认方向与规则方向一致。"
            if direction_matched
            else (
                f"已确认方向为 {event_direction_label(event.direction)}，规则方向为 "
                f"{event_direction_label(predicted_direction)}，方向未命中。"
            )
        )
    if event_form_overlap is not None:
        observed = "、".join(event_form_label(item) for item in event.event_forms)
        predicted = "、".join(event_form_label(item) for item in predicted_forms)
        parts.append(
            f"已确认形态“{observed}”与规则候选有重合。"
            if event_form_overlap
            else f"已确认形态“{observed}”未落入规则候选“{predicted}”。"
        )
    return (" " + "".join(parts)) if parts else ""


def dimension_resonance(
    bundle: ChartBundle,
    dimension: str,
    year: int,
) -> ResonanceResult:
    """用注册维度的年度窗口校验已确认经历，双盘同年参与才记为共振。"""
    spec = dimension_spec(dimension)
    cycle = next((item for item in bundle.bazi.liu_nian if item.year == year), None)
    if cycle is None:
        raise ValueError(f"流年范围未包含 {year}；请在 cast_bundle 时传入该年份")
    windows = development_windows(
        bundle,
        year,
        year,
        dimensions=(dimension,),
    )
    year_start = datetime(year, 1, 1)
    year_end = datetime(year + 1, 1, 1)
    year_windows = [
        item for item in windows
        if item.triggered and item.start < year_end and item.end > year_start
    ]
    evidence = list({
        (
            item.system.value, item.claim, tuple(item.refs), item.source,
        ): item
        for window in year_windows
        for item in window.evidence
    }.values())
    bazi_evidence = [item for item in evidence if item.system.value == "bazi"]
    vedic_evidence = [item for item in evidence if item.system.value == "vedic"]
    bazi_refs = list(dict.fromkeys(
        ref for item in bazi_evidence for ref in item.refs
    ))
    vedic_refs = list(dict.fromkeys(
        ref for item in vedic_evidence for ref in item.refs
    ))
    if not evidence:
        bazi_refs = [cycle.id, ids.bz_stem("day")]
    resonant = bool(bazi_evidence and vedic_evidence)
    if resonant:
        note = f"{spec.label}在八字流年与吠陀 dasha 中同年参与，形成双盘时间共振。"
    elif bazi_evidence:
        note = f"{spec.label}只在八字年度规则中被引动，印占未在同年重合。"
    elif vedic_evidence:
        note = f"{spec.label}只在印占 dasha 中被引动，八字未在同年重合。"
    else:
        note = f"两套系统在该年均未命中当前已实现的{spec.label}年度触发。"
    return ResonanceResult(
        dimension=dimension,
        year=year,
        resonant=resonant,
        note=note,
        bazi_period={
            "id": cycle.id,
            "pillar": cycle.pillar,
            "triggered": bool(bazi_evidence),
            "claims": [item.claim for item in bazi_evidence],
        },
        vedic_period={
            "triggered": bool(vedic_evidence),
            "claims": [item.claim for item in vedic_evidence],
        },
        highlight={"bazi": bazi_refs, "vedic": vedic_refs},
    )


def _relationship_dasha_periods(bundle: ChartBundle, year: int) -> list[dict[str, object]]:
    """找出与该公历年相交的关系 antardasha；mahadasha 只保留为长周期背景。"""
    chart = bundle.vedic
    if "dasha" not in chart.available_scope or "houses" not in chart.available_scope:
        return []
    start = datetime(year, 1, 1)
    end = datetime(year + 1, 1, 1)
    result: list[dict[str, object]] = []
    for maha in chart.dashas:
        for period in maha.get("subperiods", []):
            if not isinstance(period, dict):
                raise TypeError("dasha 子段必须为字典")
            period_start = period.get("start")
            period_end = period.get("end")
            lord = period.get("lord")
            if not isinstance(period_start, datetime) or not isinstance(period_end, datetime):
                raise TypeError("dasha 起止时间必须为 datetime")
            if not isinstance(lord, str):
                raise TypeError("dasha 主星必须为字符串")
            if (
                period_start < end
                and period_end > start
                and bool(relationship_dasha_roles(bundle, period))
                and bool(
                    set(relationship_dasha_roles(bundle, period))
                    & {"seventh_lord", "darakaraka"}
                )
            ):
                result.append(period)
    return list({str(item.get("period_id") or item["id"]): item for item in result}.values())
