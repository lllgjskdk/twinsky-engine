"""面向未来的规则化观察窗口。

输出的是需结合现实选择观察的时间段，不将流年或 dasha 信号表述为必然发生的事件。
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from typing import Any

from twinsky_engine.dimensions import dimension_spec

from . import constants, ids
from .rao import assess_topic, dasha_lord_relevance, topic_for
from .schema import (
    BlindArm,
    ChartBundle,
    Confidence,
    Evidence,
    EventDirection,
    EventForm,
    ForecastPhase,
    ForecastPriority,
    ForecastWindow,
    Polarity,
    RaoSignal,
    System,
)

_CAREER_GODS = frozenset({
    "正官", "七杀", "正印", "偏印", "食神", "伤官", "比肩", "劫财",
})
_WEALTH_GODS = frozenset({"正财", "偏财", "比肩", "劫财"})
_CHILDREN_GODS = frozenset({"食神", "伤官"})
_FAMILY_GODS = frozenset({"正印", "偏印", "正财", "偏财"})
_SUPPORT_GODS = frozenset({"正印", "偏印"})
_OUTPUT_GODS = frozenset({"食神", "伤官"})
_OFFICER_GODS = frozenset({"正官", "七杀"})
_FINANCE_GODS = frozenset({"正财", "偏财"})
_PEER_GODS = frozenset({"比肩", "劫财"})
_RISK_HOUSES = frozenset({6, 8, 12})
_GRAHA_NAMES = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星", "rahu": "罗睺", "ketu": "计都",
}
_SUPPORTIVE_DIGNITIES = frozenset({
    "exalted", "mooltrikona", "own_sign", "great_friend", "friend",
})
_STRAINED_DIGNITIES = frozenset({"debilitated", "great_enemy", "enemy"})
_DIRECT_RELATIONSHIP_ROLES = frozenset({
    "seventh_lord", "darakaraka", "natal_seventh_house",
})
_RELATIONSHIP_TIMING_ROLES = frozenset({
    "seventh_lord", "darakaraka", "natural_karaka", "natal_seventh_house",
})

_EVENT_FORM_LABELS = {
    EventForm.CAREER_ENTRY: "入职或进入新职责",
    EventForm.CAREER_GROWTH: "职责扩大或岗位上升",
    EventForm.CAREER_STABILITY: "留任稳定或结构整合",
    EventForm.CAREER_TRAINING: "培训、取证或能力沉淀",
    EventForm.CAREER_PRESSURE: "考核、竞争或责任加码",
    EventForm.CAREER_EXIT: "离职、退出或去留筛选",
    EventForm.CAREER_CHANGE: "换岗、换组织或方向重组",
    EventForm.CAREER_SELF_EMPLOYMENT: "创业或自雇",
    EventForm.BUSINESS_PARTNERSHIP: "商业合作或合伙分配",
    EventForm.RELATIONSHIP_ENTRY: "关系进入或新认识",
    EventForm.RELATIONSHIP_COMMITMENT: "确认关系、共同计划或承诺加深",
    EventForm.RELATIONSHIP_CONFLICT: "冲突、磨合或责任测试",
    EventForm.RELATIONSHIP_SEPARATION: "距离拉开、降级或分开",
    EventForm.EDUCATION_ACHIEVEMENT: "成绩、录取或成果兑现",
    EventForm.EDUCATION_TRAINING: "备考、课程、资格或论文训练",
    EventForm.EDUCATION_DELAY: "延期、卡关或门槛压力",
    EventForm.EDUCATION_CHANGE: "转方向、重考或申请取舍",
    EventForm.WEALTH_GAIN: "收入增量、回款或新资源",
    EventForm.WEALTH_STABILITY: "现金流稳定、储备增加或资产整理",
    EventForm.WEALTH_PRESSURE: "成本、回款或资金边界压力",
    EventForm.WEALTH_REALLOCATION: "收入来源或资源重新分配",
    EventForm.PROPERTY_PURCHASE: "购置准备或买入",
    EventForm.PROPERTY_STABILITY: "还款稳定、长期居住或权属整理",
    EventForm.PROPERTY_PRESSURE: "首付、负债、权属或共同责任压力",
    EventForm.PROPERTY_RELOCATION: "买卖、搬迁、用途改变或责任重分配",
    EventForm.FAMILY_SUPPORT: "家庭支持或资源接入",
    EventForm.FAMILY_CARE: "照料稳定与代际责任落实",
    EventForm.FAMILY_PRESSURE: "照料负荷、冲突或支持边界压力",
    EventForm.FAMILY_ROLE_CHANGE: "家庭角色重组或居住调整",
    EventForm.CHILDREN_ENTRY: "养育、教学或长期作品责任进入",
    EventForm.CHILDREN_CARE: "日常照料、教育投入或长期传承落实",
    EventForm.CHILDREN_PRESSURE: "照料负荷、教育门槛或资源压力",
    EventForm.CHILDREN_ROLE_CHANGE: "养育方式变化或责任重组",
    EventForm.HEALTH_SUPPORT: "保障增加、检查流程或支持资源接入",
    EventForm.HEALTH_RECOVERY: "作息恢复、保险合同或安全流程做实",
    EventForm.HEALTH_PRESSURE: "负荷、恢复不足或风险敞口压力",
    EventForm.HEALTH_ROUTINE_CHANGE: "工作方式、生活节奏或安全预案重组",
    EventForm.RELOCATION_LOCAL: "同城居住或住所调整",
    EventForm.RELOCATION_REMOTE: "跨城或远距落脚变化",
    EventForm.RELOCATION_ADMIN: "录取、签证、外派或迁动手续",
    EventForm.SIBLINGS_COLLABORATION: "同辈合作、支持网络或共同项目",
    EventForm.SIBLINGS_BOUNDARY: "分工稳定、沟通修复或资源边界做实",
    EventForm.SIBLINGS_PRESSURE: "竞争、账目、信用或退出条件压力",
    EventForm.SIBLINGS_RESTRUCTURE: "同辈关系重组或资源重新分配",
}

_EVENT_FORMS_BY_DIMENSION = {
    "career": (
        EventForm.CAREER_ENTRY,
        EventForm.CAREER_GROWTH,
        EventForm.CAREER_STABILITY,
        EventForm.CAREER_TRAINING,
        EventForm.CAREER_PRESSURE,
        EventForm.CAREER_EXIT,
        EventForm.CAREER_CHANGE,
        EventForm.CAREER_SELF_EMPLOYMENT,
        EventForm.BUSINESS_PARTNERSHIP,
    ),
    "wealth": (
        EventForm.WEALTH_GAIN,
        EventForm.WEALTH_STABILITY,
        EventForm.WEALTH_PRESSURE,
        EventForm.WEALTH_REALLOCATION,
        EventForm.BUSINESS_PARTNERSHIP,
    ),
    "property": (
        EventForm.PROPERTY_PURCHASE,
        EventForm.PROPERTY_STABILITY,
        EventForm.PROPERTY_PRESSURE,
        EventForm.PROPERTY_RELOCATION,
    ),
    "family": (
        EventForm.FAMILY_SUPPORT,
        EventForm.FAMILY_CARE,
        EventForm.FAMILY_PRESSURE,
        EventForm.FAMILY_ROLE_CHANGE,
    ),
    "children": (
        EventForm.CHILDREN_ENTRY,
        EventForm.CHILDREN_CARE,
        EventForm.CHILDREN_PRESSURE,
        EventForm.CHILDREN_ROLE_CHANGE,
    ),
    "health_prevention": (
        EventForm.HEALTH_SUPPORT,
        EventForm.HEALTH_RECOVERY,
        EventForm.HEALTH_PRESSURE,
        EventForm.HEALTH_ROUTINE_CHANGE,
    ),
    "relocation": (
        EventForm.RELOCATION_LOCAL,
        EventForm.RELOCATION_REMOTE,
        EventForm.RELOCATION_ADMIN,
    ),
    "siblings": (
        EventForm.SIBLINGS_COLLABORATION,
        EventForm.SIBLINGS_BOUNDARY,
        EventForm.SIBLINGS_PRESSURE,
        EventForm.SIBLINGS_RESTRUCTURE,
    ),
    "relationship": (
        EventForm.RELATIONSHIP_ENTRY,
        EventForm.RELATIONSHIP_COMMITMENT,
        EventForm.RELATIONSHIP_CONFLICT,
        EventForm.RELATIONSHIP_SEPARATION,
    ),
    "education": (
        EventForm.EDUCATION_ACHIEVEMENT,
        EventForm.EDUCATION_TRAINING,
        EventForm.EDUCATION_DELAY,
        EventForm.EDUCATION_CHANGE,
    ),
}

_EVENT_DIRECTION_LABELS = {
    EventDirection.EXPANSION: "扩张／进入",
    EventDirection.CONSOLIDATION: "巩固／沉淀",
    EventDirection.PRESSURE: "压力／筛选",
    EventDirection.TRANSITION: "转折／重组",
    EventDirection.UNDETERMINED: "暂不判断",
}


def event_form_label(form: EventForm) -> str:
    """返回现实事件形态的稳定中文标签。"""
    return _EVENT_FORM_LABELS[form]


def relationship_event_forms_for_signal(
    direction: EventDirection,
    branch_relation: str | None,
    vedic_direction: EventDirection,
    *,
    bazi_triggered: bool,
    vedic_triggered: bool,
    cross_triggered: bool,
    spouse_star_exposed: bool = False,
) -> list[EventForm]:
    """按关系证据出口收窄现实形态，不把压力自动写成分手。

    关系事件的“是否被引动”仍由 ``relationship_event_is_trigger`` 决定；
    本函数只负责在已经触发后区分进入、承诺、冲突和分离，供报告与盲测
    形态评分使用。分离需要更强的交叉证据，避免把单一压力窗口写成离散结果。
    """
    destructive = branch_relation in {"六冲", "六害", "三刑"}
    forms: list[EventForm] = []

    # 纯吠陀双职责但八字没有夫妻宫时点时，保留“进入”候选；
    # 同时若运期方向受压，仍如实保留磨合候选，不强行二选一。
    if direction is EventDirection.EXPANSION or (
        direction is EventDirection.TRANSITION
        and destructive
        and spouse_star_exposed
        and vedic_direction is not EventDirection.PRESSURE
    ) or (
        vedic_triggered
        and not bazi_triggered
        and branch_relation is None
    ):
        forms.append(EventForm.RELATIONSHIP_ENTRY)

    if (
        direction is EventDirection.CONSOLIDATION
        or (
            branch_relation == "六合"
            and vedic_direction is not EventDirection.PRESSURE
        )
    ):
        forms.append(EventForm.RELATIONSHIP_COMMITMENT)

    if (
        direction is EventDirection.PRESSURE
        or destructive
        or vedic_direction is EventDirection.PRESSURE
    ):
        forms.append(EventForm.RELATIONSHIP_CONFLICT)

    # 分离是结果性形态，要求两盘共同参与且有更强的破坏／转折组合：
    # 透出的配偶星叠加冲害刑，或六合关系与吠陀压力共同转折。
    separation = cross_triggered and (
        (
            destructive
            and spouse_star_exposed
            and vedic_direction is EventDirection.PRESSURE
        )
        or (
            branch_relation == "六合"
            and direction is EventDirection.TRANSITION
            and vedic_direction is EventDirection.PRESSURE
        )
    )
    if separation:
        forms.append(EventForm.RELATIONSHIP_SEPARATION)

    if not forms:
        forms = event_forms_for("relationship", direction)
    return list(dict.fromkeys(forms))


_RELATIONSHIP_STATE_ALLOWED_FORMS = {
    # 单身状态下，压力窗口只能翻译为筛选与边界，不直接套成分手。
    "single": frozenset({
        EventForm.RELATIONSHIP_ENTRY,
        EventForm.RELATIONSHIP_COMMITMENT,
    }),
    # 已有关系时，关系进入不是首要解释，保留磨合、承诺和重组。
    "partnered": frozenset({
        EventForm.RELATIONSHIP_COMMITMENT,
        EventForm.RELATIONSHIP_CONFLICT,
        EventForm.RELATIONSHIP_SEPARATION,
    }),
    # 刚结束一段关系时，优先观察重新进入与稳定承接，不重复预言旧关系分开。
    "separated": frozenset({
        EventForm.RELATIONSHIP_ENTRY,
        EventForm.RELATIONSHIP_COMMITMENT,
    }),
}


def relationship_event_forms_for_state(
    forms: list[EventForm], state: str | None,
) -> list[EventForm]:
    """按用户明确状态收窄关系事件形态；不改变规则触发或证据。"""
    allowed = _RELATIONSHIP_STATE_ALLOWED_FORMS.get(state)
    if allowed is None:
        return forms
    return [form for form in forms if form in allowed]


def relationship_state_translation(state: str | None, direction: EventDirection) -> str:
    """把同一关系方向翻译成符合已知现实状态的核验问题。"""
    translations = {
        "single": {
            EventDirection.EXPANSION: "当前单身，优先核验认识、关系进入与公开计划",
            EventDirection.CONSOLIDATION: "当前单身，若窗口内开始关系，优先核验能否进入稳定承诺；否则只作筛选背景",
            EventDirection.PRESSURE: "当前单身，优先核验错配筛选、拒绝与边界收紧，不直接翻译成分手",
            EventDirection.TRANSITION: "当前单身，优先核验新认识、旧模式清理与关系取舍，不直接翻译成复合或分手",
            EventDirection.UNDETERMINED: "当前单身，关系信号只按认识与筛选背景核验",
        },
        "partnered": {
            EventDirection.EXPANSION: "当前已有关系，优先核验升温、共同计划与责任增加，不把它写成新认识",
            EventDirection.CONSOLIDATION: "当前已有关系，优先核验承诺落实、现实磨合与共同责任",
            EventDirection.PRESSURE: "当前已有关系，优先核验冲突修复、距离拉开、责任压力与是否继续",
            EventDirection.TRANSITION: "当前已有关系，优先核验关系重组、阶段转变与去留讨论",
            EventDirection.UNDETERMINED: "当前已有关系，关系信号只按互动与承诺条件核验",
        },
        "separated": {
            EventDirection.EXPANSION: "当前已明确经历分开，优先核验重新认识、恢复信任与新的关系入口",
            EventDirection.CONSOLIDATION: "当前已明确经历分开，优先核验旧关系收尾后的稳定承接，不默认已经进入婚姻",
            EventDirection.PRESSURE: "当前已明确经历分开，优先核验情绪恢复、旧问题复盘与边界重建，不把旧冲突当成新分手",
            EventDirection.TRANSITION: "当前已明确经历分开，优先核验复合、重新开始与彻底切断",
            EventDirection.UNDETERMINED: "当前已明确经历分开，关系信号只按恢复与重新选择核验",
        },
    }
    return translations.get(state, {}).get(direction, "")


def relationship_display_verdict(
    verdict: str, direction: EventDirection, state: str | None,
) -> str:
    """为公开候选补充状态化翻译，不改底层窗口的触发与置信度。"""
    translation = relationship_state_translation(state, direction)
    if state and "；若现实已有关系" in verdict:
        # 背景窗口原本同时列出两种现实分支；已知状态后删除另一支，避免自相矛盾。
        verdict = verdict.split("；若现实已有关系", 1)[0]
    return f"{verdict}；{translation}。" if translation else verdict


def event_forms_for_dimension(dimension: str) -> list[EventForm]:
    """返回该主题允许记录的现实形态；没有受控形态的主题返回空列表。"""
    return list(_EVENT_FORMS_BY_DIMENSION.get(dimension, ()))


def event_direction_label(direction: EventDirection) -> str:
    """返回历史事件方向的稳定中文标签。"""
    return _EVENT_DIRECTION_LABELS[direction]


def event_form_catalog() -> dict[str, list[dict[str, str]]]:
    """给工作台提供单一来源的事件形态选项，避免前后端标签漂移。"""
    return {
        dimension: [
            {"value": form.value, "label": event_form_label(form)}
            for form in forms
        ]
        for dimension, forms in _EVENT_FORMS_BY_DIMENSION.items()
    }


def event_form_direction_catalog() -> dict[str, dict[str, list[str]]]:
    """返回按主题与方向筛选事件形态的前端数据。"""
    return {
        dimension: {
            direction.value: [form.value for form in event_forms_for(dimension, direction)]
            for direction in EventDirection
            if direction is not EventDirection.UNDETERMINED
        }
        for dimension in _EVENT_FORMS_BY_DIMENSION
    }


def event_direction_catalog() -> list[dict[str, str]]:
    """给工作台提供单一来源的方向选项。"""
    return [
        {"value": direction.value, "label": event_direction_label(direction)}
        for direction in EventDirection
    ]


def event_forms_for(dimension: str, direction: EventDirection) -> list[EventForm]:
    """将主题方向收窄为可核验的现实形态候选，供线上报告与盲测共用。"""
    forms = {
        "career": {
            EventDirection.EXPANSION: [EventForm.CAREER_ENTRY, EventForm.CAREER_GROWTH],
            EventDirection.CONSOLIDATION: [
                EventForm.CAREER_STABILITY, EventForm.CAREER_TRAINING,
            ],
            # 压力只说明负荷、考核或责任加码；离职／退出必须有转折或现实离开证据。
            EventDirection.PRESSURE: [EventForm.CAREER_PRESSURE],
            EventDirection.TRANSITION: [
                EventForm.CAREER_CHANGE, EventForm.CAREER_EXIT,
                EventForm.CAREER_SELF_EMPLOYMENT,
                EventForm.BUSINESS_PARTNERSHIP,
            ],
        },
        "relationship": {
            EventDirection.EXPANSION: [EventForm.RELATIONSHIP_ENTRY],
            EventDirection.CONSOLIDATION: [EventForm.RELATIONSHIP_COMMITMENT],
            EventDirection.PRESSURE: [
                EventForm.RELATIONSHIP_CONFLICT, EventForm.RELATIONSHIP_SEPARATION,
            ],
            EventDirection.TRANSITION: [
                EventForm.RELATIONSHIP_ENTRY, EventForm.RELATIONSHIP_SEPARATION,
            ],
        },
        "education": {
            EventDirection.EXPANSION: [EventForm.EDUCATION_ACHIEVEMENT],
            EventDirection.CONSOLIDATION: [EventForm.EDUCATION_TRAINING],
            EventDirection.PRESSURE: [EventForm.EDUCATION_DELAY],
            EventDirection.TRANSITION: [EventForm.EDUCATION_CHANGE],
        },
        "wealth": {
            EventDirection.EXPANSION: [EventForm.WEALTH_GAIN],
            EventDirection.CONSOLIDATION: [EventForm.WEALTH_STABILITY],
            EventDirection.PRESSURE: [
                EventForm.WEALTH_PRESSURE, EventForm.BUSINESS_PARTNERSHIP,
            ],
            EventDirection.TRANSITION: [EventForm.WEALTH_REALLOCATION],
        },
        "property": {
            EventDirection.EXPANSION: [EventForm.PROPERTY_PURCHASE],
            EventDirection.CONSOLIDATION: [EventForm.PROPERTY_STABILITY],
            EventDirection.PRESSURE: [EventForm.PROPERTY_PRESSURE],
            EventDirection.TRANSITION: [EventForm.PROPERTY_RELOCATION],
        },
        "family": {
            EventDirection.EXPANSION: [EventForm.FAMILY_SUPPORT],
            EventDirection.CONSOLIDATION: [EventForm.FAMILY_CARE],
            EventDirection.PRESSURE: [EventForm.FAMILY_PRESSURE],
            EventDirection.TRANSITION: [EventForm.FAMILY_ROLE_CHANGE],
        },
        "children": {
            EventDirection.EXPANSION: [EventForm.CHILDREN_ENTRY],
            EventDirection.CONSOLIDATION: [EventForm.CHILDREN_CARE],
            EventDirection.PRESSURE: [EventForm.CHILDREN_PRESSURE],
            EventDirection.TRANSITION: [EventForm.CHILDREN_ROLE_CHANGE],
        },
        "health_prevention": {
            EventDirection.EXPANSION: [EventForm.HEALTH_SUPPORT],
            EventDirection.CONSOLIDATION: [EventForm.HEALTH_RECOVERY],
            EventDirection.PRESSURE: [EventForm.HEALTH_PRESSURE],
            EventDirection.TRANSITION: [EventForm.HEALTH_ROUTINE_CHANGE],
        },
        "relocation": {
            EventDirection.EXPANSION: [EventForm.RELOCATION_REMOTE],
            EventDirection.CONSOLIDATION: [EventForm.RELOCATION_LOCAL],
            EventDirection.PRESSURE: [EventForm.RELOCATION_ADMIN],
            EventDirection.TRANSITION: [EventForm.RELOCATION_REMOTE],
        },
        "siblings": {
            EventDirection.EXPANSION: [EventForm.SIBLINGS_COLLABORATION],
            EventDirection.CONSOLIDATION: [EventForm.SIBLINGS_BOUNDARY],
            EventDirection.PRESSURE: [EventForm.SIBLINGS_PRESSURE],
            EventDirection.TRANSITION: [EventForm.SIBLINGS_RESTRUCTURE],
        },
    }
    return list(forms.get(dimension, {}).get(direction, ()))


def validate_event_labels(
    dimension: str,
    direction: EventDirection,
    event_forms: list[EventForm],
) -> None:
    """验证主题、方向与现实形态三者一致，避免污染历史或盲测评分。"""
    allowed_dimension = set(event_forms_for_dimension(dimension))
    invalid_dimension = [
        form.value for form in event_forms if form not in allowed_dimension
    ]
    if invalid_dimension:
        raise ValueError(
            "事件形态与观察主题不匹配："
            f"{dimension} -> {invalid_dimension}"
        )
    if direction is EventDirection.UNDETERMINED:
        return
    allowed_direction = set(event_forms_for(dimension, direction))
    # 现实事件可以跨越相邻阶段：离职后创业仍可标为一次“转折”，
    # 商业合作既可能是财富压力，也可能是资源重组；这些兼容项只用于
    # 校验用户标签，不改变预测层的候选集合。
    compatible = {
        ("career", EventDirection.TRANSITION): {EventForm.CAREER_EXIT},
        ("career", EventDirection.PRESSURE): {EventForm.BUSINESS_PARTNERSHIP},
        ("wealth", EventDirection.TRANSITION): {EventForm.BUSINESS_PARTNERSHIP},
    }.get((dimension, direction), set())
    allowed_direction |= compatible
    invalid_direction = [
        form.value for form in event_forms if form not in allowed_direction
    ]
    if invalid_direction:
        raise ValueError(
            "事件形态与事件方向不匹配："
            f"{direction.value} -> {invalid_direction}"
        )


def development_windows(
    bundle: ChartBundle,
    start_year: int,
    end_year: int,
    dimensions: tuple[str, ...] | None = None,
    *,
    period_level: str = "antardasha",
    relationship_state: str | None = None,
) -> list[ForecastWindow]:
    """按问题维度生成八字流年与 Vimshottari 共同参与的观察窗口。"""
    if start_year > end_year:
        raise ValueError("起始年份不能晚于结束年份")
    if period_level not in {"antardasha", "pratyantardasha"}:
        raise ValueError("Vimshottari 时点层级只支持 antardasha 或 pratyantardasha")
    if dimensions is None:
        return _legacy_development_windows(bundle, start_year, end_year)
    selected = tuple(
        item for item in dimensions
        if dimension_spec(item).forecast_profile is not None
    )
    if not selected:
        return []

    windows: list[ForecastWindow] = []
    for year in range(start_year, end_year + 1):
        cycle = next((item for item in bundle.bazi.liu_nian if item.year == year), None)
        if cycle is None:
            continue
        year_start = datetime(year, 1, 1)
        year_end = datetime(year + 1, 1, 1)
        dasha_periods = _dasha_periods_between(
            bundle, year_start, year_end, level=period_level,
        )
        for dimension in selected:
            profile = dimension_spec(dimension).forecast_profile
            assert profile is not None
            relevant_periods = [
                period for period in dasha_periods
                if _dasha_is_relevant(bundle, period, profile)
            ]
            if not relevant_periods:
                window = _dimension_window(
                    bundle, cycle, None, dimension,
                    relationship_state=relationship_state,
                )
                if window is not None:
                    windows.append(window)
                continue
            for period in relevant_periods:
                window = _dimension_window(
                    bundle, cycle, period, dimension,
                    relationship_state=relationship_state,
                )
                if window is not None:
                    windows.append(window)
    windows.extend(_dayun_transition_windows(bundle, start_year, end_year, selected))
    return sorted(windows, key=lambda item: (item.start, item.dimension))


def vedic_periods_between(
    bundle: ChartBundle,
    start: datetime,
    end: datetime,
    *,
    level: str = "antardasha",
) -> list[dict[str, Any]]:
    """返回时间区间内真实重叠的 Vimshottari 运期。"""
    return _dasha_periods_between(bundle, start, end, level=level)


def vedic_period_is_relevant(
    bundle: ChartBundle,
    period: dict[str, Any],
    dimension: str,
) -> bool:
    """复用时间线的既有主题门槛检查一段吠陀运期。"""
    profile = dimension_spec(dimension).forecast_profile
    return bool(profile and _dasha_is_relevant(bundle, period, profile))


def compact_forecast_phases(windows: list[ForecastWindow]) -> list[ForecastPhase]:
    """合并日期相邻且判断完全相同的窗口，保留全部原始证据。"""
    grouped: dict[tuple[datetime, datetime], list[ForecastWindow]] = {}
    for item in windows:
        grouped.setdefault((item.start, item.end), []).append(item)

    phases: list[ForecastPhase] = []
    for (start, end), items in sorted(grouped.items(), key=lambda item: item[0]):
        items = sorted(items, key=lambda item: item.dimension)
        if (
            phases
            and phases[-1].end == start
            and _phase_signature(phases[-1].windows) == _phase_signature(items)
        ):
            previous = phases[-1]
            merged_windows = [*previous.windows, *items]
            phases[-1] = ForecastPhase(
                start=previous.start,
                end=end,
                windows=merged_windows,
                priority=_phase_priority(merged_windows),
            )
            continue
        phases.append(ForecastPhase(
            start=start,
            end=end,
            windows=items,
            priority=_phase_priority(items),
        ))
    return phases


def merge_adjacent_forecast_windows(
    windows: list[ForecastWindow],
) -> list[ForecastWindow]:
    """合并同主题、同信号且首尾相接的窗口，保留全部证据。"""
    grouped: dict[str, list[ForecastWindow]] = {}
    for item in windows:
        grouped.setdefault(item.dimension, []).append(item)

    merged: list[ForecastWindow] = []
    for dimension_windows in grouped.values():
        ordered = sorted(dimension_windows, key=lambda item: (item.start, item.end))
        for item in ordered:
            if merged and merged[-1].dimension == item.dimension and merged[-1].end == item.start:
                previous = merged[-1]
                if _window_merge_signature(previous) == _window_merge_signature(item):
                    merged[-1] = replace(
                        previous,
                        end=item.end,
                        evidence=_merge_evidence(previous.evidence, item.evidence),
                    )
                    continue
            merged.append(item)
    return sorted(merged, key=lambda item: (item.start, item.dimension))


def _window_merge_signature(window: ForecastWindow) -> tuple[object, ...]:
    """只比较会改变公开含义的字段；日期和证据位置不参与合并。"""
    return (
        window.dimension,
        window.verdict,
        window.confidence.value,
        window.direction.value,
        window.triggered,
        window.history_calibration or "",
        window.rule_signal.value if window.rule_signal is not None else "",
        tuple(sorted(window.arm_predictions.items())),
        tuple(form.value for form in window.event_forms),
    )


def _merge_evidence(
    left: list[Evidence],
    right: list[Evidence],
) -> list[Evidence]:
    """合并窗口证据并按稳定来源聚合，不丢失任何 refs 或原始 claim。"""
    grouped: dict[tuple[object, ...], list[Evidence]] = {}
    order: list[tuple[object, ...]] = []
    for item in [*left, *right]:
        key = (item.system, item.polarity, item.weight, item.source)
        if key not in grouped:
            grouped[key] = []
            order.append(key)
        grouped[key].append(item)

    result: list[Evidence] = []
    for key in order:
        items = grouped[key]
        claims: list[str] = []
        refs: list[str] = []
        for item in items:
            if item.claim not in claims:
                claims.append(item.claim)
            for ref in item.refs:
                if ref not in refs:
                    refs.append(ref)
        first = items[0]
        result.append(replace(
            first,
            claim="；".join(claims),
            refs=refs,
        ))
    return result


def _phase_signature(windows: list[ForecastWindow]) -> tuple[tuple[str, ...], ...]:
    """只用公开判断签名决定是否可合并，不因证据位置不同制造重复段落。"""
    return tuple(sorted(
        (
            item.dimension,
            item.verdict,
            item.direction.value,
            str(item.triggered),
            item.confidence.value,
            item.history_calibration or "",
        )
        for item in windows
    ))


def _phase_priority(windows: list[ForecastWindow]) -> ForecastPriority:
    """两盘均参与且阶段内全部为高置信度时，标为优先核验窗口。"""
    is_core = all(
        item.triggered
        and item.confidence is Confidence.HIGH
        and {evidence.system for evidence in item.evidence} == {System.BAZI, System.VEDIC}
        for item in windows
    )
    return ForecastPriority.CORE if is_core else ForecastPriority.SUPPORTING


def _dimension_window(
    bundle: ChartBundle,
    cycle: Any,
    vedic_period: dict[str, Any] | None,
    dimension: str,
    *,
    relationship_state: str | None = None,
) -> ForecastWindow | None:
    """将单年十神与真实重叠的 antardasha 组合为主题窗口。"""
    profile = dimension_spec(dimension).forecast_profile
    if profile is None:
        return None
    gods = [cycle.stem_ten_god, *cycle.branch_ten_gods]
    triggers = _profile_gods(bundle, profile)
    bazi_god = _bazi_profile_trigger(gods, profile, triggers)
    bazi_context_god = next((god for god in gods if god in triggers), None)
    stateful_triggered = False
    bazi_triggered = False
    vedic_triggered = False
    cross_triggered = False
    spouse_star_exposed = False
    vedic_roles: tuple[str, ...] = ()
    risk_relations = (
        _risk_branch_relations(bundle, cycle.branch)
        if profile in {"risk_prevention", "relocation"} else []
    )
    branch_relation = (
        constants.branch_relation(cycle.branch, bundle.bazi.branches["day"])
        if profile == "relationship" else
        "、".join(f"{pillar}支{relation}" for relation, pillar in risk_relations)
        if risk_relations else None
    )
    if profile == "relationship":
        context_god = bazi_god
        context_relation = branch_relation
        collaboration_overlap = _has_collaboration_overlap(cycle)
        # 天干透出的配偶星与地支藏干不是同一强度：前者是可见的年度
        # 关系端，后者只保留为背景。透干桥接还要通过关系职责去重门槛，
        # 才允许跨盘立案；这不会把单一配偶星升级成事件。
        spouse_star_exposed = (
            bazi_god is not None
            and cycle.stem_ten_god == bazi_god
            and bazi_god in triggers
        )
        bazi_context = bazi_god is not None or branch_relation is not None
        bazi_triggered = relationship_bazi_is_trigger(bazi_god, branch_relation)
        vedic_roles = (
            relationship_dasha_roles(bundle, vedic_period)
            if vedic_period is not None else ()
        )
        vedic_triggered = relationship_event_is_trigger(None, None, vedic_roles)
        # 未来窗口与历史校验共用同一事件门槛：吠陀必须至少承担两项
        # 独立关系职责；若八字也出现关系背景，则必须同时命中配偶星
        # 与夫妻宫，避免把单一八字背景拼成恋爱。八字没有关系背景时，
        # 吠陀的独立双职责可以单独成立，但仍只记为单系统信号。
        cross_triggered = relationship_event_is_trigger(
            bazi_god,
            branch_relation,
            vedic_roles,
            spouse_star_exposed=spouse_star_exposed,
        )
        stateful_triggered = (
            _relationship_stateful_trigger(
                relationship_state,
                spouse_star_exposed=spouse_star_exposed,
                branch_relation=branch_relation,
                vedic_roles=vedic_roles,
            )
            if not cross_triggered and not bazi_triggered and not vedic_triggered
            else False
        )
        # 单盘事件仍可独立进入预测侧：八字同时命中配偶星与夫妻宫时，
        # 保留八字臂；吠陀满足两项独立关系职责时，保留吠陀臂。
        # 另一侧的单一背景不得被拼接进证据，也不得抬高为双盘事件。
        if (
            not cross_triggered
            and not bazi_triggered
            and not vedic_triggered
            and not stateful_triggered
        ):
            return _relationship_context_window(
                cycle, context_god, context_relation,
                vedic_period=None,
                vedic_roles=(),
                collaboration_overlap=collaboration_overlap,
            )
        if not cross_triggered and not stateful_triggered:
            if bazi_triggered:
                vedic_period = None
            else:
                bazi_god = None
                branch_relation = None
    if (
        profile == "education"
        and bazi_god is None
        and vedic_period is None
        and bazi_context_god is not None
    ):
        return _education_context_window(cycle, bazi_context_god)
    if (
        profile == "property"
        and bazi_god is None
        and vedic_period is None
        and bazi_context_god is not None
    ):
        return _property_context_window(cycle, bazi_context_god)
    if (
        profile == "relocation"
        and not _relocation_context_gate(bundle, risk_relations, vedic_period)
    ):
        return None
    if profile == "relocation" and not _relocation_timing_gate(
        bundle, risk_relations, vedic_period,
    ):
        # 第四宫／D4 或单纯原居牵动只保留为住所背景，不计为迁居事件。
        return _relocation_context_window(bundle, cycle, risk_relations, vedic_period)
    if bazi_god is None and branch_relation is None and vedic_period is None:
        return None

    evidence: list[Evidence] = []
    if bazi_god is not None or branch_relation is not None:
        evidence.append(Evidence(
            system=System.BAZI,
            claim=_bazi_window_claim(cycle.year, bazi_god, profile, branch_relation),
            refs=_bazi_window_refs(bundle, cycle, profile, risk_relations),
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source=f"子平法·{_profile_label(profile)}流年触发",
        ))
    if vedic_period is not None:
        lord = str(vedic_period["lord"])
        period_label = _dasha_level_label(str(vedic_period.get("level", "antardasha")))
        house = int(bundle.vedic.grahas[lord]["house"])
        topic = topic_for(profile, bundle.vedic.birth.gender)
        if topic is not None:
            varga_house = int(bundle.vedic.vargas[topic.varga]["grahas"][lord]["house"])
            refs = [
                str(vedic_period["id"]),
                ids.vd_graha(lord),
                ids.vd_graha(lord, topic.varga),
                ids.vd_house(varga_house, topic.varga),
            ]
        else:
            refs = [str(vedic_period["id"]), ids.vd_graha(lord), ids.vd_house(house)]
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=(
                f"该阶段处于{_GRAHA_NAMES[lord]}{period_label}，主星在 D1"
                + (f" 与 {topic.varga.upper()} 双侧参与" if topic is not None else " 参与")
                + f"{_profile_label(profile)}主题"
            ),
            refs=refs,
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source="Rao教学法·Vimshottari 双侧耦合",
        ))
    both = len(evidence) == 2
    direction = _event_direction(
        bundle, profile, bazi_god, branch_relation, vedic_period,
    )
    event_forms = (
        relationship_event_forms_for_signal(
            direction,
            branch_relation,
            _vedic_event_direction(bundle, profile, vedic_period),
            bazi_triggered=bazi_triggered,
            vedic_triggered=vedic_triggered,
            cross_triggered=cross_triggered,
            spouse_star_exposed=spouse_star_exposed,
        )
        if profile == "relationship"
        else event_forms_for(dimension, direction)
    )
    if profile == "relationship" and relationship_state is not None:
        event_forms = relationship_event_forms_for_state(event_forms, relationship_state)
        if stateful_triggered and not event_forms:
            event_forms = _relationship_stateful_event_forms(
                relationship_state,
                branch_relation=branch_relation,
                spouse_star_exposed=spouse_star_exposed,
                vedic_roles=vedic_roles,
            )
    if profile == "career" and bazi_god not in _PEER_GODS:
        event_forms = [
            form for form in event_forms
            if form is not EventForm.BUSINESS_PARTNERSHIP
        ]
    if (
        profile == "career"
        and bazi_god == "劫财"
        and direction is EventDirection.PRESSURE
        and EventForm.BUSINESS_PARTNERSHIP not in event_forms
    ):
        event_forms.append(EventForm.BUSINESS_PARTNERSHIP)
    start = datetime(cycle.year, 1, 1)
    end = datetime(cycle.year + 1, 1, 1)
    if vedic_period is not None:
        period_start = vedic_period.get("start")
        period_end = vedic_period.get("end")
        if not isinstance(period_start, datetime) or not isinstance(period_end, datetime):
            raise ValueError("Vimshottari antardasha 缺少有效起止日期")
        start = max(start, period_start)
        end = min(end, period_end)
        if start >= end:
            return None
    return ForecastWindow(
        dimension=dimension,
        start=start,
        end=end,
        verdict=_window_verdict(
            bundle, profile, bazi_god, branch_relation, vedic_period, both, direction,
        ),
        confidence=(
            Confidence.LOW
            if stateful_triggered and not (both or bazi_triggered or vedic_triggered)
            else Confidence.HIGH if both else Confidence.MEDIUM
        ),
        evidence=evidence,
        direction=direction,
        triggered=(
            bool(stateful_triggered or bazi_triggered or vedic_triggered or cross_triggered)
            if profile == "relationship" else True
        ),
        rule_signal=(
            RaoSignal.TIMING
            if vedic_period is not None and topic_for(profile, bundle.vedic.birth.gender) is not None
            else None
        ),
        arm_predictions={
            BlindArm.ANY_SIGNAL.value: True,
            BlindArm.BAZI_ONLY.value: (
                bazi_triggered
                if profile == "relationship"
                else bazi_god is not None or branch_relation is not None
            ),
            BlindArm.VEDIC_ONLY.value: (
                vedic_triggered
                if profile == "relationship"
                else vedic_period is not None
            ),
            # 夫妻宫时点可以与吠陀双职责合并立案，但这不是八字单盘
            # 独立过门；消融统计必须保留两条臂的真实状态。
            BlindArm.CROSS_SYSTEM.value: (
                cross_triggered and (bazi_triggered or spouse_star_exposed)
                if profile == "relationship"
                else both
            ),
        },
        event_forms=event_forms,
    )


def _relationship_stateful_trigger(
    state: str | None,
    *,
    spouse_star_exposed: bool,
    branch_relation: str | None,
    vedic_roles: tuple[str, ...],
) -> bool:
    """仅在用户明确提供关系状态时，补一条低置信现实条件路径。

    这不是盘面放宽：盲测与历史回放不传 state，因此仍使用严格门槛。
    单身优先接受可见配偶星、夫妻宫六合或单一吠陀关系职责；已有关系
    优先接受夫妻宫时点或单一关系职责；分开后只接受重新进入的可见信号。
    """
    roles = set(vedic_roles)
    has_direct_role = bool(roles & _DIRECT_RELATIONSHIP_ROLES)
    if state == "single":
        return spouse_star_exposed or branch_relation == "六合" or has_direct_role
    if state == "partnered":
        return branch_relation is not None or has_direct_role
    if state == "separated":
        return spouse_star_exposed or has_direct_role
    return False


def _relationship_stateful_event_forms(
    state: str,
    *,
    branch_relation: str | None,
    spouse_star_exposed: bool,
    vedic_roles: tuple[str, ...],
) -> list[EventForm]:
    """为现实状态路径给出最小形态集合，避免低置信窗口空泛。"""
    has_role = bool(set(vedic_roles) & _DIRECT_RELATIONSHIP_ROLES)
    if state == "single":
        if branch_relation == "六合":
            return [EventForm.RELATIONSHIP_COMMITMENT]
        if spouse_star_exposed or has_role:
            return [EventForm.RELATIONSHIP_ENTRY]
    if state == "partnered":
        if branch_relation == "六合":
            return [EventForm.RELATIONSHIP_COMMITMENT]
        if branch_relation is not None or has_role:
            return [EventForm.RELATIONSHIP_CONFLICT]
    if state == "separated" and (spouse_star_exposed or has_role):
        return [EventForm.RELATIONSHIP_ENTRY]
    return []


def _relationship_context_window(
    cycle: Any,
    spouse_god: str | None,
    branch_relation: str | None,
    *,
    vedic_period: dict[str, Any] | None = None,
    vedic_roles: tuple[str, ...] = (),
    collaboration_overlap: bool = False,
) -> ForecastWindow:
    """显式返回未达事件门槛的关系背景，避免把“无触发”伪装成无回答。"""
    contexts: list[str] = []
    refs = [cycle.id]
    if spouse_god is not None:
        contexts.append(f"配偶星{spouse_god}")
        refs.append(ids.bz_stem("day"))
    if branch_relation is not None:
        contexts.append(f"夫妻宫{branch_relation}")
        refs.append(ids.bz_branch("day"))
    if not contexts:
        contexts.append("未见配偶星或夫妻宫时点信号")
        refs.append(ids.bz_branch("day"))
    context_text = "、".join(contexts)
    evidence: list[Evidence] = [Evidence(
        system=System.BAZI,
        claim=f"{cycle.year} 流年的{context_text}未构成关系事件触发",
        refs=list(dict.fromkeys(refs)),
        polarity=Polarity.NEUTRAL,
        weight=0.5,
        source="关系时间规则·单侧流年只作背景",
    )]
    if vedic_period is not None:
        lord = str(vedic_period["lord"])
        role_labels = {
            "seventh_lord": "七宫主",
            "darakaraka": "关系对象指示星",
            "natural_karaka": "关系自然指示星",
            "natal_seventh_house": "本命七宫落星",
        }
        roles = "、".join(role_labels.get(item, item) for item in vedic_roles)
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=(
                f"该阶段处于{_GRAHA_NAMES[lord]}{_dasha_level_label(str(vedic_period.get('level', 'antardasha')))}，"
                f"主星承担{roles or '关系相关'}，但未与八字共同达到关系事件门槛"
            ),
            refs=[str(vedic_period["id"]), ids.vd_graha(lord)],
            polarity=Polarity.NEUTRAL,
            weight=0.5,
            source="关系时间规则·单侧运期只作背景",
        ))
        contexts.append(f"吠陀{_GRAHA_NAMES[lord]}运期")
        context_text = "、".join(contexts)
    context_text = "、".join(contexts)
    state_note = (
        "若现实已有关系，优先核验互动升温、责任加深或边界重议；"
        "若现实无关系，只保留认识与筛选背景。"
        if spouse_god is not None else
        "若现实已有关系，优先核验磨合、距离与重组；"
        "若现实无关系，不把夫妻宫互动翻译成分手。"
    )
    collaboration_note = (
        "同时出现同侪／资源分配信号；若当年有事业合作，先区分商业拍档压力与亲密关系事件。"
        if collaboration_overlap else ""
    )
    background_forms: list[EventForm] = []
    if spouse_god is not None:
        background_forms.append(EventForm.RELATIONSHIP_ENTRY)
    if branch_relation == "六合":
        background_forms.append(EventForm.RELATIONSHIP_COMMITMENT)
    elif branch_relation in {"六冲", "六害", "三刑"}:
        background_forms.append(EventForm.RELATIONSHIP_CONFLICT)
    return ForecastWindow(
        dimension="relationship",
        start=datetime(cycle.year, 1, 1),
        end=datetime(cycle.year + 1, 1, 1),
        verdict=(
            f"该年只识别到{context_text}，未达到关系事件的双条件门槛；"
            f"{state_note}{collaboration_note}"
        ),
        confidence=Confidence.LOW,
        evidence=evidence,
        direction=EventDirection.UNDETERMINED,
        triggered=False,
        arm_predictions={
            # 背景窗口保留证据与可见解释，但未过事件门槛，不能进入任何预测臂。
            BlindArm.ANY_SIGNAL.value: False,
            BlindArm.BAZI_ONLY.value: False,
            BlindArm.VEDIC_ONLY.value: False,
            BlindArm.CROSS_SYSTEM.value: False,
        },
        event_forms=list(dict.fromkeys(background_forms)),
    )


def _property_context_window(cycle: Any, god: str) -> ForecastWindow:
    """保留单侧印财背景，避免把弱住所信号静默丢失。"""
    role = "支持／居住基础" if god in _SUPPORT_GODS else "资金／资源安排"
    scenario = (
        "优先核验家庭支持、居住稳定与长期落脚"
        if god in _SUPPORT_GODS else
        "优先核验现金流、首付／还款准备与资产责任分配"
    )
    return ForecastWindow(
        dimension="property",
        start=datetime(cycle.year, 1, 1),
        end=datetime(cycle.year + 1, 1, 1),
        verdict=(
            f"该年只识别到{role}信号，未达到住所资产事件的印财双因素门槛；"
            f"{scenario}，不预设买房、卖房、搬家或权属结果。"
        ),
        confidence=Confidence.LOW,
        evidence=[Evidence(
            system=System.BAZI,
            claim=f"{cycle.year} 流年仅出现{god}，住所与固定资产只作背景核验",
            refs=[cycle.id, ids.bz_stem("day")],
            polarity=Polarity.NEUTRAL,
            weight=0.5,
            source="住所时间规则·单侧印财只作背景",
        )],
        direction=EventDirection.UNDETERMINED,
        triggered=False,
        arm_predictions={arm.value: False for arm in BlindArm},
    )


def _education_context_window(cycle: Any, god: str) -> ForecastWindow:
    """保留教育单端信号，但不把它升格为考试或录取事件。"""
    if god in _SUPPORT_GODS:
        role = "印星输入端"
        scenario = "优先核验备考、课程、导师支持、资格准备或延期补基础"
    else:
        role = "食伤输出端"
        scenario = "优先核验考试反馈、申请结果、论文交付、重考或方向转换"
    return ForecastWindow(
        dimension="education",
        start=datetime(cycle.year, 1, 1),
        end=datetime(cycle.year + 1, 1, 1),
        verdict=(
            f"该年只识别到{role}{god}，未达到印与食伤同年参与的事件门槛；"
            f"{scenario}，不预设录取、落榜或学历结果。"
        ),
        confidence=Confidence.LOW,
        evidence=[Evidence(
            system=System.BAZI,
            claim=f"{cycle.year} 流年的{role}{god}未构成教育双因素触发",
            refs=[cycle.id, ids.bz_stem("day")],
            polarity=Polarity.NEUTRAL,
            weight=0.5,
            source="子平法·教育单因素只作背景",
        )],
        direction=EventDirection.UNDETERMINED,
        triggered=False,
        arm_predictions={arm.value: False for arm in BlindArm},
    )


def _bazi_window_claim(
    year: int,
    god: str | None,
    dimension: str,
    branch_relation: str | None,
) -> str:
    """把年度十神转换为限定在当前维度的观察信号。"""
    if dimension == "career":
        if god in _PEER_GODS:
            return (
                f"{year} 流年含{god}，职业合作、分工与资源边界成为该年的观察主题；"
                "优先核验合伙、同侪竞争或自主承担，不等于必然创业或发生冲突"
            )
        theme = (
            "职责、资格与竞争" if god in _OFFICER_GODS else
            ("学习、资质与支持" if god in {"正印", "偏印"} else "输出、表达与方法沉淀")
        )
    elif dimension == "wealth":
        theme = "资源机会与现实回报" if god in _FINANCE_GODS else "合作分配、竞争与资金边界"
    elif dimension == "children":
        return (
            f"{year} 流年含{god}，养育、教学、长期作品或后期责任更值得观察；"
            "该信号不等于怀孕或生育事件"
        )
    elif dimension == "family":
        return (
            f"{year} 流年含{god}，家庭支持、居住基础、照料责任或资源分工更值得核验；"
            "不据此预言具体亲属事件"
        )
    elif dimension == "property":
        return (
            f"{year} 流年同时出现印星与财星，居住基础、资源安排和权责条件进入核验范围；"
            "不等于必然买房、卖房或搬家"
        )
    elif dimension == "education":
        return (
            f"{year} 流年同时出现印星与食伤，学习输入、训练反馈和输出验证进入核验范围；"
            "不等于必然考试、录取或留学"
        )
    elif dimension == "siblings":
        return (
            f"{year} 流年天干与藏干同时出现比劫，同辈协作、竞争和资源边界进入核验范围；"
            "不等于必然发生手足事件"
        )
    elif dimension == "relocation":
        return (
            f"{year} 流年地支与本命形成{branch_relation}，原居、个人路径或现实落脚进入迁动核验；"
            "只建立迁居候选，不等于必然搬家或出国"
        )
    elif dimension == "risk_prevention":
        return (
            f"{year} 流年地支与本命形成{branch_relation}，只提示需要增加恢复、流程检查与安全余量；"
            "不等于必然意外、疾病或损失"
        )
    else:
        clauses = []
        if god is not None:
            clauses.append(f"配偶星{god}被引动")
        if branch_relation is not None:
            clauses.append(f"流年地支与夫妻宫形成{branch_relation}")
        return f"{year} 年{'，'.join(clauses)}，关系选择、边界与承诺条件需要显性化"
    return f"{year} 流年含{god}，{theme}成为该年的观察主题"


def _window_verdict(
    bundle: ChartBundle,
    dimension: str,
    bazi_god: str | None,
    branch_relation: str | None,
    vedic_period: dict[str, Any] | None,
    both: bool,
    direction: EventDirection,
) -> str:
    """生成不越过证据边界的年度主判断。"""
    direction_note = _direction_note(dimension, direction)
    dasha_label = (
        f"{_GRAHA_NAMES[str(vedic_period['lord'])]}"
        f"{_dasha_level_label(str(vedic_period.get('level', 'antardasha')))}"
        if vedic_period is not None else ""
    )
    if dimension == "career":
        if vedic_period is not None and _topic_varga_is_strained(
            bundle, "career", str(vedic_period["lord"]),
        ):
            participation = f"八字流年与{dasha_label}" if both else dasha_label
            return (
                f"{participation}在该阶段参与事业主题；"
                f"D10 迁移层受损，现实形态上，{_career_varga_pressure_scenario(bundle, str(vedic_period['lord']))}；"
                "候选顺序不等于事件已经发生，"
                "也不等于升级或入职。"
            )
        if both:
            return f"八字流年与{dasha_label}在该阶段共同参与事业主题；{direction_note}这不等于升级或入职，应用职责、资格、成果和评价标准分别核验。"
        if bazi_god in _OFFICER_GODS:
            return f"职责、资格或竞争主题被八字流年引动；{direction_note}不把压力或考核直接翻译成升级。"
        if bazi_god in _PEER_GODS:
            return (
                f"同侪合作与自主承担主题被八字流年引动；{direction_note}"
                "优先检查合伙分工、决定权与退出条件。"
            )
        if bazi_god is not None:
            return f"学习或输出主题被引动；{direction_note}实际结果可能是准备、延期、转向或落地，不预设职位变化。"
        return f"{dasha_label}把职业场域推到前台；{direction_note}只观察角色、平台和责任结构，不预设具体事件。"
    if dimension == "relationship":
        if both:
            return f"八字关系时点因素与{dasha_label}的关系职责在该阶段共同参与；{direction_note}这是关系核验窗口，不等于必然恋爱、结婚或分手。"
        if branch_relation in {"六冲", "六害", "三刑"}:
            return "夫妻宫的冲害刑主题被流年引动；适合放慢重大承诺，先校验冲突修复、现实分工和退出边界。"
        if bazi_god is not None or branch_relation == "六合":
            return "配偶星或夫妻宫在该年更易进入可观察层；宜用持续行动与共同决策能力判断是否值得深化。"
        return f"{dasha_label}同时承担至少两项独立关系职责；{direction_note}仍需用现实互动核验，不预设具体事件。"
    if dimension == "children":
        if both:
            return f"八字食伤与{dasha_label}在该阶段共同参与；{direction_note}养育、教学、作品或子女责任需分开核验，不等于必然怀孕或生产。"
        if bazi_god is not None:
            return f"食伤流年使表达、培育和后期责任更显性；{direction_note}应结合现实角色判断落在作品、学生还是家庭责任。"
        return f"{dasha_label}参与第五宫相关主题；{direction_note}只观察创造、教育与养育责任，不预设生育事件。"
    if dimension == "family":
        if both:
            return f"八字印财与{dasha_label}在该阶段共同参与第四／第九宫主题；{direction_note}家庭支持、居住和责任分工需分开核验，不等于必然发生具体家事。"
        if bazi_god is not None:
            return f"印财流年使照料、支持、居住或资源分工更显性；{direction_note}宜先确认责任人与现实边界。"
        return f"{dasha_label}参与家庭主题；{direction_note}只观察居住基础、支持与代际责任，不预设亲属事件。"
    if dimension == "property":
        if both:
            return f"八字印财组合与{dasha_label}在该阶段共同参与 D1／D4 住所资产主题；{direction_note}只核验居住、现金流、权属与责任条件，不预设买卖或搬迁。"
        if bazi_god is not None:
            return f"流年印财组合使居住基础与资源安排更显性；{direction_note}应以现金流、权属和责任条件核验。"
        return f"{dasha_label}在 D1 与 D4 双侧参与；{direction_note}只观察住所资产承接，不预设具体事件。"
    if dimension == "education":
        if both:
            return f"八字印与食伤组合、{dasha_label}在该阶段共同参与 D1／D24 教育主题；{direction_note}只核验输入、训练、反馈与成果，不保证录取或学历。"
        if bazi_god is not None:
            return f"流年印与食伤组合使学习输入和输出验证同时显性；{direction_note}应以真实训练成果核验。"
        return f"{dasha_label}在 D1 与 D24 双侧参与；{direction_note}只观察教育训练承接，不预设考试结果。"
    if dimension == "siblings":
        if both:
            return f"八字比劫双位置与{dasha_label}在该阶段共同参与 D1／D3 同辈主题；{direction_note}只核验协作、沟通和分配边界，不预设手足事件。"
        if bazi_god is not None:
            return f"流年比劫在天干与藏干同时出现，使同辈协作和分配边界更显性；{direction_note}宜先明确账目、分工和退出条件。"
        return f"{dasha_label}在 D1 与 D3 双侧参与；{direction_note}只观察同辈协作结构，不推断他人隐私。"
    if dimension == "relocation":
        distance = _relocation_distance_candidate(bundle, vedic_period)
        if both:
            return (
                f"八字地支牵动与{dasha_label}在该阶段共同参与 D1／D4 迁居主题；"
                f"{direction_note}{distance}这是一段迁动核验窗口，不等于必然搬迁或跨境。"
            )
        if branch_relation is not None:
            return f"流年牵动原居与个人路径；{direction_note}只有现实地点或手续变化才能确认迁居。"
        return f"{dasha_label}在 D1 与 D4 双侧参与住所迁动；{direction_note}{distance}不预设具体地点。"
    if dimension == "risk_prevention":
        if both:
            return f"八字地支互动与{dasha_label}在该阶段共同参与第六／八／十二宫主题；{direction_note}宜提高作息、驾驶器械、合同保险和就医沟通的安全余量，不等于必然意外或疾病。"
        if branch_relation is not None:
            return f"八字流年出现地支合冲害；{direction_note}将其作为流程复核、恢复和行动余量提醒，不预设具体事故或损失。"
        return f"{dasha_label}参与风险管理宫位主题；{direction_note}只检查维护、保障和恢复安排，不预设疾病或意外。"
    if both:
        return f"八字流年与{dasha_label}在该阶段共同参与资源主题；{direction_note}机会与分配条件应同时核验，避免只看收入而忽略成本、期限和风险敞口。"
    if bazi_god in _FINANCE_GODS:
        return f"财星流年使项目、收入或资源安排更值得关注；{direction_note}用真实现金流和留存率检验机会质量。"
    if bazi_god in _PEER_GODS:
        return f"比劫流年使合作分配、同侪竞争与资金边界成为重点；{direction_note}借贷、担保和合伙条件宜书面化。"
    return f"{dasha_label}参与资源场域；{direction_note}只复盘收入来源、积累方式与持续成本，不据此承诺收益。"


def _direction_note(dimension: str, direction: EventDirection) -> str:
    """把规则方向收窄成可核验的事件形态，不将候选写成事实。"""
    scenarios = {
        "career": {
            EventDirection.EXPANSION: "优先区分职责扩大、项目落地与岗位上升",
            EventDirection.CONSOLIDATION: "优先区分培训取证、留任整合与能力做实",
            EventDirection.PRESSURE: "优先区分考核、竞争、责任加码与去留筛选",
            EventDirection.TRANSITION: "优先区分换岗、换组织、职责重组与工作方式变化",
            EventDirection.UNDETERMINED: "当前不足以在入职、升迁、转岗与离职之间排序",
        },
        "relationship": {
            EventDirection.EXPANSION: "优先区分新认识、关系进入、公开与共同计划增加",
            EventDirection.CONSOLIDATION: "优先区分确认关系、现实磨合、同居与婚姻承接",
            EventDirection.PRESSURE: "优先区分冲突升级、距离拉开、责任测试与退出讨论",
            EventDirection.TRANSITION: "优先区分进入、复合、关系降级与结束，须结合当时关系状态",
            EventDirection.UNDETERMINED: "当前不足以在开始、继续、深化与结束之间排序",
        },
        "education": {
            EventDirection.EXPANSION: "优先区分录取、成绩兑现、项目通过与成果公开",
            EventDirection.CONSOLIDATION: "优先区分备考、课程训练、资格累积与论文推进",
            EventDirection.PRESSURE: "优先区分落榜、延期、论文卡关与资格门槛",
            EventDirection.TRANSITION: "优先区分转方向、重考、申请取舍与从准备转入结果阶段",
            EventDirection.UNDETERMINED: "当前不足以在备考、录取、延期与转向之间排序",
        },
        "wealth": {
            EventDirection.EXPANSION: "优先区分收入增量、项目回款与新资源接入",
            EventDirection.CONSOLIDATION: "优先区分现金流稳定、储备增加与资产结构整理",
            EventDirection.PRESSURE: "优先区分成本上升、合作分配、借贷担保与回款压力",
            EventDirection.TRANSITION: "优先区分收入来源更换、大额支出与资源重新分配",
            EventDirection.UNDETERMINED: "当前不足以在增收、支出、投入与留存之间排序",
        },
        "family": {
            EventDirection.EXPANSION: "优先区分支持增加、家庭资源接入与责任扩展",
            EventDirection.CONSOLIDATION: "优先区分照料稳定、居住整合与代际责任落实",
            EventDirection.PRESSURE: "优先区分照料负荷、家庭冲突、责任加码与支持边界",
            EventDirection.TRANSITION: "优先区分家庭角色重组、居住调整与支持方式变化",
            EventDirection.UNDETERMINED: "当前不足以在支持、照料、冲突与角色重组之间排序",
        },
        "property": {
            EventDirection.EXPANSION: "优先区分购置准备、资源接入与居住条件改善",
            EventDirection.CONSOLIDATION: "优先区分还款稳定、权属整理与长期居住承接",
            EventDirection.PRESSURE: "优先区分现金流、负债、权属与共同责任压力",
            EventDirection.TRANSITION: "优先区分买卖、搬迁、用途改变与资产责任重分配",
            EventDirection.UNDETERMINED: "当前不足以在购置、调整、出售与责任承接之间排序",
        },
        "relocation": {
            EventDirection.EXPANSION: "优先区分求学、工作、关系或家庭支持带来的地点变化",
            EventDirection.CONSOLIDATION: "优先区分稳定落脚、同城居住与长期住所承接",
            EventDirection.PRESSURE: "优先区分手续、距离、居住成本与支持系统压力",
            EventDirection.TRANSITION: "优先区分同城调整、跨城迁动与跨境计划，不混为一谈",
            EventDirection.UNDETERMINED: "当前不足以在住所调整、跨城与跨境之间排序",
        },
        "children": {
            EventDirection.EXPANSION: "优先区分生育、养育、教学与长期作品责任",
            EventDirection.CONSOLIDATION: "优先区分日常照料、教育投入与长期传承落实",
            EventDirection.PRESSURE: "优先区分照料负荷、教育门槛、时间冲突与资源压力",
            EventDirection.TRANSITION: "优先区分角色进入、养育方式变化与责任重组",
            EventDirection.UNDETERMINED: "当前不足以在生育、养育、教学与作品之间排序",
        },
        "siblings": {
            EventDirection.EXPANSION: "优先区分同辈合作、支持网络扩大与共同项目",
            EventDirection.CONSOLIDATION: "优先区分分工稳定、沟通修复与资源边界做实",
            EventDirection.PRESSURE: "优先区分竞争、账目、信用与退出条件压力",
            EventDirection.TRANSITION: "优先区分同辈关系重组、合作方式变化与资源重新分配",
            EventDirection.UNDETERMINED: "当前不足以在合作、竞争、疏离与重组之间排序",
        },
        "risk_prevention": {
            EventDirection.EXPANSION: "优先区分保障增加、流程完善与支持资源接入",
            EventDirection.CONSOLIDATION: "优先区分作息恢复、保险合同与安全流程做实",
            EventDirection.PRESSURE: "优先区分负荷、恢复不足、流程漏洞与风险敞口",
            EventDirection.TRANSITION: "优先区分工作方式、生活节奏与安全预案重组",
            EventDirection.UNDETERMINED: "当前只能确认风险管理主题参与，不排序具体风险",
        },
    }
    generic = {
        EventDirection.EXPANSION: "优先核验新机会、外部增量与现实承接",
        EventDirection.CONSOLIDATION: "优先核验准备、稳定、整合与责任落实",
        EventDirection.PRESSURE: "优先核验压力、门槛、筛选与损耗来源",
        EventDirection.TRANSITION: "优先核验方向转折、责任交接与结构重组",
        EventDirection.UNDETERMINED: "当前只能确认主题参与，不对具体结果排序",
    }
    scenario = scenarios.get(dimension, {}).get(direction, generic[direction])
    return f"现实形态上，{scenario}；候选顺序不等于事件已经发生。"


def _event_direction(
    bundle: ChartBundle,
    profile: str,
    bazi_god: str | None,
    branch_relation: str | None,
    vedic_period: dict[str, Any] | None,
) -> EventDirection:
    """先独立判断八字与流运方向，再合并；主题激活本身不得当作上升。"""
    vedic_direction = _vedic_event_direction(bundle, profile, vedic_period)
    # Rao 迁移层决定事业如何兑现：D10 落入 6/8/12 或落陷时，
    # 不能被 D1 尊贵度或八字印星直接洗成“留任稳固”。
    if (
        profile == "career"
        and vedic_direction is EventDirection.PRESSURE
        and vedic_period is not None
        and _topic_varga_is_strained(bundle, profile, str(vedic_period["lord"]))
    ):
        return EventDirection.PRESSURE
    directions = [
        _bazi_event_direction(profile, bazi_god, branch_relation),
        vedic_direction,
    ]
    active = [item for item in directions if item is not EventDirection.UNDETERMINED]
    if not active:
        return EventDirection.UNDETERMINED
    if len(set(active)) == 1:
        return active[0]
    return EventDirection.TRANSITION


def _bazi_event_direction(
    profile: str,
    god: str | None,
    branch_relation: str | None,
) -> EventDirection:
    """按当前维度解读流年十神，避免同一十神在所有问题中同向。"""
    if profile == "career":
        if god in _OFFICER_GODS:
            return EventDirection.PRESSURE
        if god in {"正印", "偏印"}:
            return EventDirection.CONSOLIDATION
        if god in {"食神", "伤官"}:
            return EventDirection.TRANSITION
        if god == "劫财":
            return EventDirection.PRESSURE
        if god == "比肩":
            return EventDirection.TRANSITION
    if profile == "wealth":
        if god in _FINANCE_GODS:
            return EventDirection.EXPANSION
        if god in _PEER_GODS:
            return EventDirection.PRESSURE
    if profile == "relationship":
        if branch_relation == "六合":
            return EventDirection.CONSOLIDATION
        if branch_relation in {"六冲", "六害", "三刑"}:
            return EventDirection.PRESSURE
    if profile == "children" and god is not None:
        return EventDirection.TRANSITION
    if profile == "family":
        if god in {"正印", "偏印"}:
            return EventDirection.CONSOLIDATION
        if god in _FINANCE_GODS:
            return EventDirection.TRANSITION
    if profile == "property":
        if god in _FINANCE_GODS:
            return EventDirection.EXPANSION
        if god in _SUPPORT_GODS:
            return EventDirection.CONSOLIDATION
    if profile == "education":
        if god in _SUPPORT_GODS:
            return EventDirection.CONSOLIDATION
        if god in _OUTPUT_GODS:
            return EventDirection.EXPANSION
    if profile == "siblings" and god is not None:
        return EventDirection.PRESSURE if god == "劫财" else EventDirection.TRANSITION
    if profile == "risk_prevention" and branch_relation is not None:
        return EventDirection.PRESSURE
    if profile == "relocation" and branch_relation is not None:
        return EventDirection.TRANSITION
    return EventDirection.UNDETERMINED


def _vedic_event_direction(
    bundle: ChartBundle,
    profile: str,
    period: dict[str, Any] | None,
) -> EventDirection:
    """以次运主星的本命宫位与尊贵度判断方向，不从“相关”直接推导“利好”。"""
    if period is None:
        return EventDirection.UNDETERMINED
    lord = str(period["lord"])
    graha = bundle.vedic.grahas[lord]
    house = int(graha["house"])
    dignity = str(graha.get("dignity", "neutral"))
    if _topic_varga_is_strained(bundle, profile, lord):
        return EventDirection.PRESSURE
    if profile == "career":
        d10 = bundle.vedic.vargas.get("d10", {}).get("grahas", {}).get(lord, {})
        if (
            int(d10.get("house", 0)) == 3
            and str(d10.get("dignity", "neutral")) not in _SUPPORTIVE_DIGNITIES
        ):
            return EventDirection.TRANSITION
    if dignity in _STRAINED_DIGNITIES or house in {6, 8, 12}:
        return EventDirection.PRESSURE
    if profile == "relationship":
        if dignity in _SUPPORTIVE_DIGNITIES:
            return EventDirection.CONSOLIDATION
        return EventDirection.TRANSITION
    topic_houses = {
        "career": {10, 11},
        "wealth": {2, 11},
        "children": {5},
        "family": {4, 9},
        "property": {4},
        "education": {4, 5},
        "siblings": {3},
        "relocation": {4, 9, 12},
    }.get(profile, set())
    if house in topic_houses and dignity in _SUPPORTIVE_DIGNITIES:
        return EventDirection.EXPANSION
    if house in topic_houses:
        return EventDirection.TRANSITION
    if dignity in _SUPPORTIVE_DIGNITIES:
        return EventDirection.CONSOLIDATION
    return EventDirection.UNDETERMINED


def _topic_varga_is_strained(bundle: ChartBundle, profile: str, lord: str) -> bool:
    """判断次运主星投射到主题分盘后是否受损。"""
    topic = topic_for(profile, bundle.vedic.birth.gender)
    if topic is None or topic.varga not in bundle.vedic.vargas:
        return False
    data = bundle.vedic.vargas[topic.varga]["grahas"][lord]
    return (
        int(data["house"]) in _RISK_HOUSES
        or str(data.get("dignity", "neutral")) in _STRAINED_DIGNITIES
    )


def _career_varga_pressure_scenario(bundle: ChartBundle, lord: str) -> str:
    """按 D10 受损位置排序事业现实形态。"""
    data = bundle.vedic.vargas["d10"]["grahas"][lord]
    house = int(data["house"])
    if house == 12:
        return "优先区分失位、离职、退出组织、幕后过渡与职业中断"
    if house == 8:
        return "优先区分突发重组、角色断裂、职责中断与去留决策"
    if house == 6:
        return "优先区分工作负荷、同业竞争、组织冲突与服务型责任加码"
    return "优先区分能力受挫、评价不利、角色错配与重新定位"


def _dasha_is_relevant(
    bundle: ChartBundle,
    period: dict[str, Any],
    dimension: str,
) -> bool:
    """判断一段 antardasha 是否直接参与主题；mahadasha 不充当年度触发。"""
    if "houses" not in bundle.vedic.available_scope:
        return False
    chart = bundle.vedic
    if dimension == "risk_prevention":
        targets = {
            str(chart.houses[number]["lord"])
            for number in _RISK_HOUSES
        }
        houses = _RISK_HOUSES
        lord = str(period["lord"])
        return lord in targets or int(chart.grahas[lord]["house"]) in houses

    topic = topic_for(dimension, chart.birth.gender)
    if topic is None:
        return False
    if not assess_topic(chart, topic).d1.promise:
        return False
    d1_related, varga_related = dasha_lord_relevance(
        chart, topic, str(period["lord"]),
    )
    if dimension == "relationship":
        roles = set(relationship_dasha_roles(bundle, period))
        return bool(roles & _DIRECT_RELATIONSHIP_ROLES) and d1_related and varga_related
    if dimension in {"career", "wealth", "family"}:
        # 自然指示星只提供主题背景，不单独把一整段次运升格为年度事件。
        # 须再承担主题宫主、宫内星或已登记的 Jaimini 角色。
        d1_related = str(period["lord"]) in _direct_d1_topic_lords(chart, topic)
    return d1_related and varga_related


def _direct_d1_topic_lords(chart: Any, topic: Any) -> set[str]:
    """返回可独立通过年度时点门槛的 D1 直接角色。"""
    result: set[str] = set()
    for number in topic.houses:
        result.add(str(chart.houses[number]["lord"]))
        result.update(
            name for name, data in chart.grahas.items()
            if int(data["house"]) == number
        )
    jaimini_role = {
        "career": "Amatyakaraka",
        "family": "Matrikaraka",
    }.get(topic.key)
    if jaimini_role is not None and chart.karakas.get(jaimini_role) is not None:
        result.add(str(chart.karakas[jaimini_role]["graha"]))
    return result


def relationship_bazi_is_trigger(
    spouse_god: str | None,
    spouse_palace_relation: str | None,
) -> bool:
    """关系事件候选必须同时有配偶星与夫妻宫时点信号。"""
    return spouse_god is not None and spouse_palace_relation is not None


def relationship_event_is_trigger(
    spouse_god: str | None,
    spouse_palace_relation: str | None,
    dasha_roles: tuple[str, ...],
    *,
    spouse_star_exposed: bool = False,
) -> bool:
    """关系事件唯一门槛，供未来窗口与历史校验共用。

    ``spouse_star_exposed`` 只表示八字配偶星在流年天干透出；它不能
    单独立案，且不能用带 Darakaraka 重叠的角色组合绕过独立性门槛。
    """
    roles = set(dasha_roles)
    if not roles & _RELATIONSHIP_TIMING_ROLES:
        return False
    # 本命七宫落星与自然指示星可以进入时间候选，但单独出现只能算背景。
    # 事件仍需至少两个独立的直接关系职责；若八字已有关系背景，
    # 还必须同时出现配偶星与夫妻宫时点信号。
    vedic_triggered = (
        bool(roles & _DIRECT_RELATIONSHIP_ROLES)
        and len(dasha_roles) >= 2
    )
    bazi_context = spouse_god is not None or spouse_palace_relation is not None
    # 夫妻宫本身的流年合冲害刑已经是独立的时点信号；配偶星单独
    # 出现仍不足以立案，避免把常年可见的配偶星翻译成恋爱事件。
    # 透干桥接是补充路径，不把 Darakaraka 与七宫主／自然指示星的
    # 同一颗行星重复计数为跨盘独立证据；这条路径只接受没有 DK
    # 重叠的双职责组合。夫妻宫时点或纯吠陀无八字背景仍走原门槛。
    exposed_bridge = (
        spouse_star_exposed
        and len(dasha_roles) >= 2
        and "darakaraka" not in roles
    )
    return vedic_triggered and (
        spouse_palace_relation is not None
        or not bazi_context
        or exposed_bridge
    )


def relationship_dasha_roles(
    bundle: ChartBundle,
    period: dict[str, Any],
) -> tuple[str, ...]:
    """返回次运主星实际承担的独立关系职责；D9 只确认不计时点。"""
    chart = bundle.vedic
    if "houses" not in chart.available_scope:
        return ()
    lord = str(period["lord"])
    roles: list[str] = []
    if lord == str(chart.houses[7]["lord"]):
        roles.append("seventh_lord")
    darakaraka = chart.karakas.get("Darakaraka")
    if darakaraka is not None and lord == str(darakaraka["graha"]):
        roles.append("darakaraka")
    if lord in _relationship_karakas(bundle):
        roles.append("natural_karaka")
    if int(chart.grahas[lord]["house"]) == 7:
        roles.append("natal_seventh_house")
    return tuple(roles)


def _dasha_periods_between(
    bundle: ChartBundle,
    start: datetime,
    end: datetime,
    *,
    level: str,
) -> list[dict[str, Any]]:
    """返回与区间真实相交的二级或三级运，不按年中单点抽样。"""
    periods: list[dict[str, Any]] = []
    for mahadasha in bundle.vedic.dashas:
        for antar in mahadasha.get("subperiods", []):
            if not isinstance(antar, dict):
                continue
            candidates = antar.get("subperiods", []) if level == "pratyantardasha" else [antar]
            for period in candidates:
                if not isinstance(period, dict):
                    continue
                period_start = period.get("start")
                period_end = period.get("end")
                if not isinstance(period_start, datetime) or not isinstance(period_end, datetime):
                    continue
                if period_start < end and period_end > start:
                    periods.append(period)
    return sorted(periods, key=lambda item: item["start"])


def _dasha_level_label(level: str) -> str:
    return "三级运" if level == "pratyantardasha" else "次运"


def _dasha_path_at(bundle: ChartBundle, moment: datetime) -> list[dict[str, Any]]:
    """取得指定时刻覆盖的 maha／antara／pratyantara 路径。"""
    for maha in bundle.vedic.dashas:
        path = _period_path(maha, moment)
        if path:
            return path
    return []


def _period_path(period: dict[str, Any], moment: datetime) -> list[dict[str, Any]]:
    """递归取得包含指定时刻的 dasha 分支。"""
    start = period.get("start")
    end = period.get("end")
    if not isinstance(start, datetime) or not isinstance(end, datetime) or not start <= moment < end:
        return []
    for child in period.get("subperiods", []):
        if isinstance(child, dict):
            child_path = _period_path(child, moment)
            if child_path:
                return [period, *child_path]
    return [period]


def _dayun_transition_windows(
    bundle: ChartBundle,
    start_year: int,
    end_year: int,
    dimensions: tuple[str, ...],
) -> list[ForecastWindow]:
    """大运切换只作为长期配置变化，不预设具体事件。"""
    windows: list[ForecastWindow] = []
    for dayun in bundle.bazi.da_yun:
        if not start_year <= dayun.start_year <= end_year:
            continue
        for dimension in dimensions:
            profile = dimension_spec(dimension).forecast_profile
            if profile is None:
                continue
            windows.append(ForecastWindow(
                dimension=dimension,
                start=dayun.start_date,
                end=dayun.end_date,
                verdict=(
                    "大运切换使职业能力、平台与责任结构进入新的十年配置，适合在交运前后复盘可迁移能力。"
                    if profile == "career" else
                    "大运切换使收入来源、资源承接和风险边界进入新的十年配置，适合在交运前后重做现金流规划。"
                    if profile == "wealth" else
                    "大运切换使养育、教学、长期作品与后期责任进入新的十年配置；不据此预设生育事件。"
                    if profile == "children" else
                    "大运切换使居住基础、照料方式、家庭支持与资源分工进入新的十年配置；不据此预设亲属事件。"
                    if profile == "family" else
                    "大运切换使住所需求、资源承接与权责条件进入新的十年配置；不据此预设房产事件。"
                    if profile == "property" else
                    "大运切换使学习输入、训练方式与输出验证进入新的十年配置；不据此预设考试结果。"
                    if profile == "education" else
                    "大运切换使同辈协作、竞争与资源边界进入新的十年配置；不据此预设手足事件。"
                    if profile == "siblings" else
                    "大运切换使原居、跨城与远距安排进入新的十年配置；只作迁动背景，不预设搬迁或跨境。"
                    if profile == "relocation" else
                    "大运切换使生活负荷、恢复与风险管理进入新的十年配置；适合重做安全预案，不预设事故或疾病。"
                    if profile == "risk_prevention" else
                    "大运切换使关系对象、互动方式与承诺边界进入新的长周期配置；交运前后宜核对真实关系状态，不预设婚恋事件。"
                ),
                confidence=Confidence.MEDIUM,
                direction=EventDirection.TRANSITION,
                triggered=False,
                arm_predictions={arm.value: False for arm in BlindArm},
                evidence=[Evidence(
                    system=System.BAZI,
                    claim=f"大运进入{dayun.pillar}，长期主题开始重新配置",
                    refs=[dayun.id],
                    polarity=Polarity.NEUTRAL,
                    weight=1.0,
                    source="子平法·大运切换",
                )],
            ))
    return windows


def upcoming_development_windows(
    bundle: ChartBundle,
    start_year: int,
    end_year: int,
    *,
    dimensions: tuple[str, ...],
    as_of: date,
    scope_start: date | None = None,
    scope_end: date | None = None,
    scope_label: str | None = None,
    scope_granularity: str | None = None,
    relationship_state: str | None = None,
) -> list[ForecastWindow]:
    """在线未来回答按提问日与显式日期范围过滤，并公开时间精度边界。"""
    cutoff_date = max(as_of, scope_start) if scope_start is not None else as_of
    cutoff = datetime.combine(cutoff_date, datetime.min.time())
    ceiling = (
        datetime.combine(scope_end, datetime.min.time())
        if scope_end is not None else None
    )
    windows: list[ForecastWindow] = []
    for item in development_windows(
        bundle,
        start_year,
        end_year,
        dimensions=dimensions,
        period_level="pratyantardasha" if scope_end is not None else "antardasha",
        relationship_state=relationship_state,
    ):
        if item.end <= cutoff or (ceiling is not None and item.start >= ceiling):
            continue
        precision = _window_time_precision(item)
        if ceiling is not None and precision == "transition" and not cutoff <= item.start < ceiling:
            continue
        start = max(item.start, cutoff)
        end = min(item.end, ceiling) if ceiling is not None else item.end
        if start >= end:
            continue
        if ceiling is not None and precision == "annual":
            label = scope_label or f"{cutoff_date.isoformat()} 至 {scope_end.isoformat()}"
            windows.append(replace(
                item,
                start=start,
                end=end,
                verdict=(
                    f"{label}只与{item.start.year}年的年度背景相交；当前规则缺少流月或"
                    f"可定位次运，不能据此断言该时段发生事件。年度背景：{item.verdict}"
                ),
                confidence=Confidence.LOW,
                direction=EventDirection.UNDETERMINED,
                triggered=False,
                rule_signal=None,
                arm_predictions={key: False for key in item.arm_predictions},
                event_forms=[],
            ))
            continue
        if ceiling is not None and precision == "period":
            label = scope_label or f"{cutoff_date.isoformat()} 至 {scope_end.isoformat()}"
            precision_phrase = _scope_precision_phrase(scope_granularity, label)
            windows.append(replace(
                item,
                start=start,
                end=end,
                verdict=(
                    f"{label}与真实三级运区间相交；这只说明主题背景在所问时段有效，"
                    f"不等于事件精确发生在{precision_phrase}。{item.verdict}"
                ),
            ))
            continue
        windows.append(replace(item, start=start, end=end))
    return windows


def _scope_precision_phrase(granularity: str | None, label: str) -> str:
    """把月份、季度和半年边界写成对应粒度，避免把宽窗口伪装成月级预测。"""
    phrases = {
        "month": "该月",
        "quarter": "该季度",
        "half_year": "该半年",
        "rolling_months": "所问月份范围",
    }
    if granularity in phrases:
        return phrases[granularity]
    if "季度" in label:
        return "该季度"
    if "半年" in label:
        return "该半年"
    if "个月" in label:
        return "所问月份范围"
    if "月" in label:
        return "该月"
    return "该时段"


def _window_time_precision(window: ForecastWindow) -> str:
    """区分年度背景、真实 dasha 区间与有精确交运日的长期切换。"""
    sources = {item.source for item in window.evidence}
    if "子平法·大运切换" in sources:
        return "transition"
    if "Rao教学法·Vimshottari 双侧耦合" in sources:
        return "period"
    return "annual"


def _legacy_development_windows(
    bundle: ChartBundle,
    start_year: int,
    end_year: int,
) -> list[ForecastWindow]:
    """兼容尚未完成专属时间规则的其他维度。"""
    windows: list[ForecastWindow] = []
    for cycle in bundle.bazi.liu_nian:
        if not start_year <= cycle.year <= end_year or cycle.stem_ten_god not in _OFFICER_GODS:
            continue
        windows.append(ForecastWindow(
            dimension="development",
            start=datetime(cycle.year, 1, 1),
            end=datetime(cycle.year + 1, 1, 1),
            verdict="该年官杀流年被引动，可把职责、资格、组织规则或竞争压力作为重点观察主题。",
            confidence=Confidence.MEDIUM,
            direction=EventDirection.PRESSURE,
            evidence=[Evidence(
                system=System.BAZI,
                claim=f"流年天干为{cycle.stem_ten_god}，触发职责与外部标准主题",
                refs=[cycle.id, ids.bz_stem("month")],
                polarity=Polarity.NEUTRAL,
                weight=1.0,
                source="子平法·官杀流年",
            )],
        ))
    windows.extend(_dayun_transition_windows(bundle, start_year, end_year, ("career",)))
    return sorted(windows, key=lambda item: item.start)


def _profile_gods(bundle: ChartBundle, profile: str) -> frozenset[str]:
    """以问题档案取流年十神，关系维度按性别区分配偶星。"""
    if profile == "career":
        return _CAREER_GODS
    if profile == "wealth":
        return _WEALTH_GODS
    if profile == "children":
        return _CHILDREN_GODS
    if profile == "family":
        return _FAMILY_GODS
    if profile == "property":
        return _FAMILY_GODS
    if profile == "education":
        return _SUPPORT_GODS | _OUTPUT_GODS
    if profile == "siblings":
        return _PEER_GODS
    if profile == "risk_prevention":
        return frozenset()
    if profile == "relocation":
        return frozenset()
    return dimension_spec("relationship").history_gods_for(bundle.bazi.birth.gender)


def _has_collaboration_overlap(cycle: Any) -> bool:
    """标记关系窗口中同时出现比劫，供商业合作与亲密关系分流。"""
    gods = {cycle.stem_ten_god, *cycle.branch_ten_gods}
    return bool(gods & _PEER_GODS)


def _bazi_profile_trigger(
    gods: list[str],
    profile: str,
    allowed: frozenset[str],
) -> str | None:
    """执行细分主题的双因素门槛；旧主题保持原有单因素规则。"""
    present = set(gods)
    if profile in {"career", "wealth", "family"}:
        # 流年天干是已显性的年度事件端；地支藏干只作背景，
        # 否则六个事业十神会让几乎每年都被标成事业年。
        return gods[0] if gods[0] in allowed else None
    if profile == "property":
        return next((god for god in gods if god in _FINANCE_GODS), None) if (
            present & _SUPPORT_GODS and present & _FINANCE_GODS
        ) else None
    if profile == "education":
        return next((god for god in gods if god in _OUTPUT_GODS), None) if (
            present & _SUPPORT_GODS and present & _OUTPUT_GODS
        ) else None
    if profile == "siblings":
        return gods[0] if gods[0] in _PEER_GODS and any(
            god in _PEER_GODS for god in gods[1:]
        ) else None
    if profile == "relocation":
        return None
    return next((god for god in gods if god in allowed), None)


def _relationship_karakas(bundle: ChartBundle) -> set[str]:
    """返回关系时间轴可消费的自然指示星。"""
    if bundle.bazi.birth.gender.lower() == "female":
        return {"jupiter", "venus"}
    if bundle.bazi.birth.gender.lower() == "male":
        return {"venus"}
    return {"venus", "jupiter"}


def _risk_branch_relations(
    bundle: ChartBundle,
    transit_branch: str,
) -> list[tuple[str, str]]:
    """返回流年地支与本命四支的直接六合、六冲、六害。"""
    result: list[tuple[str, str]] = []
    for pillar in ("year", "month", "day", "hour"):
        relation = constants.branch_relation(transit_branch, bundle.bazi.branches[pillar])
        if relation is not None:
            result.append((relation, pillar))
    return result


def _bazi_window_refs(
    bundle: ChartBundle,
    cycle: Any,
    profile: str,
    risk_relations: list[tuple[str, str]],
) -> list[str]:
    """只高亮实际参与年度判断的流年与本命位置。"""
    if profile == "relationship":
        return [cycle.id, ids.bz_branch("day")]
    if profile in {"risk_prevention", "relocation"}:
        return [
            cycle.id,
            *(ids.bz_branch(pillar) for _, pillar in risk_relations[:3]),
        ]
    return [cycle.id, ids.bz_stem("day")]


def _profile_label(profile: str) -> str:
    """时间轴公开主题名称。"""
    return {
        "career": "事业",
        "wealth": "财富",
        "relationship": "关系",
        "children": "养育与传承",
        "family": "家庭与支持",
        "property": "住所与固定资产",
        "education": "教育与学习",
        "siblings": "手足与同辈",
        "relocation": "迁居与远距流动",
        "risk_prevention": "健康与风险防范",
    }[profile]


def _relocation_distance_candidate(
    bundle: ChartBundle,
    period: dict[str, Any] | None,
) -> str:
    """仅按 D1 第九／十二宫职责区分远距候选，不猜国家和方位。"""
    if period is None:
        return ""
    chart = bundle.vedic
    lord = str(period["lord"])
    long_distance_lords = {str(chart.houses[number]["lord"]) for number in (9, 12)}
    house = int(chart.grahas[lord]["house"])
    if lord in long_distance_lords or house in {9, 12}:
        return "第九／十二宫职责同时参与，因此在已有录取、签证或外派条件时增加远距／跨境候选；"
    return "信号主要落在住所调整层，优先核验同城或跨城变化；"


def _relocation_timing_gate(
    bundle: ChartBundle,
    risk_relations: list[tuple[str, str]],
    period: dict[str, Any] | None,
) -> bool:
    """只为有远距职责的次运建立年度迁居窗口。"""
    if period is None or not risk_relations:
        return False
    chart = bundle.vedic
    lord = str(period["lord"])
    return (
        lord in {
            str(chart.houses[number]["lord"])
            for number in (9, 12)
        }
        or int(chart.grahas[lord]["house"]) in {9, 12}
    )


def _relocation_context_gate(
    bundle: ChartBundle,
    risk_relations: list[tuple[str, str]],
    period: dict[str, Any] | None,
) -> bool:
    """决定是否值得保留一条住所或原居背景，而非直接丢弃。"""
    if period is None:
        return False
    lord = str(period["lord"])
    house = int(bundle.vedic.grahas[lord]["house"])
    return bool(risk_relations) or house == 4


def _relocation_context_window(
    bundle: ChartBundle,
    cycle: Any,
    risk_relations: list[tuple[str, str]],
    vedic_period: dict[str, Any],
) -> ForecastWindow:
    """把住所背景与远距迁居事件分开，避免同城变化造成迁居误报。"""
    relation_text = (
        "、".join(f"{pillar}支{relation}" for relation, pillar in risk_relations)
        or "未见流年地支直接牵动"
    )
    lord = str(vedic_period["lord"])
    event_forms = (
        [EventForm.RELOCATION_LOCAL]
        if risk_relations else
        []
    )
    return ForecastWindow(
        dimension="relocation",
        start=max(datetime(cycle.year, 1, 1), vedic_period["start"]),
        end=min(datetime(cycle.year + 1, 1, 1), vedic_period["end"]),
        verdict=(
            f"该阶段只识别到{relation_text}与{_GRAHA_NAMES[lord]}次运的住所背景；"
            "优先核验同城居住、住宿安排或家庭落脚变化，未达到跨城／跨境迁居事件门槛。"
        ),
        confidence=Confidence.LOW,
        evidence=[
            Evidence(
                system=System.BAZI,
                claim=f"{cycle.year} 流年{relation_text}，只作原居与住所背景",
                refs=[cycle.id, *(
                    ids.bz_branch(pillar) for _, pillar in risk_relations[:3]
                )] or [cycle.id],
                polarity=Polarity.NEUTRAL,
                weight=0.5,
                source="迁居时间规则·住所背景",
            ),
            Evidence(
                system=System.VEDIC,
                claim=f"该阶段处于{_GRAHA_NAMES[lord]}次运，参与 D1／D4 住所主题",
                refs=[str(vedic_period["id"]), ids.vd_graha(lord), ids.vd_graha(lord, "d4")],
                polarity=Polarity.NEUTRAL,
                weight=0.5,
                source="迁居时间规则·住所背景",
            ),
        ],
        direction=EventDirection.UNDETERMINED,
        triggered=False,
        arm_predictions={
            BlindArm.ANY_SIGNAL.value: False,
            BlindArm.BAZI_ONLY.value: False,
            BlindArm.VEDIC_ONLY.value: False,
            BlindArm.CROSS_SYSTEM.value: False,
        },
        event_forms=event_forms,
    )
