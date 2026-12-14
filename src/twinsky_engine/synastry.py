"""双方合盘的最小可审计规则。

合盘只做三层事情：双方原局、各自当前运势、运势与对方原局的互动。
它不把单方第七宫或一次跨盘接触直接升级为恋爱、结婚或分手事件。
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
import re
from typing import Any

from . import constants, ids
from .narrative import user_language
from .schema import (
    PairAssessment,
    PairChartBundle,
    PairEvidence,
    Polarity,
    System,
)

_PILLARS = ("year", "month", "day", "hour")
_PILLAR_LABELS = {"year": "年", "month": "月", "day": "日", "hour": "时"}
_GRAHA_LABELS = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星",
    "rahu": "罗睺", "ketu": "计都",
}
_DIGNITY_LABELS = {
    "exalted": "入旺", "mooltrikona": "本垣高位", "own_sign": "入庙",
    "own": "入庙", "friend": "友好", "neutral": "常态",
    "enemy": "受限", "debilitated": "落陷",
}


def cross_chart_facts(
    pair: PairChartBundle, *, topic: str, systems: tuple[str, ...],
    bazi_layers: tuple[str, ...] = ("branches", "day_masters"),
    year_range: tuple[int, int] | None = None,
) -> list[PairEvidence]:
    """Read-only cross-chart positions for LLM interpretation, without a score.

    Reuse the pair engine's branch relations and whole-sign house calculation.
    Include both directions and all returned houses rather than selecting only
    contacts preclassified as supportive or pressured by the legacy report.
    """
    if topic not in {"relationship", "collaboration", "property", "children"}:
        raise ValueError("topic 必须是 relationship、collaboration、property 或 children")
    result = []
    if "bazi" in systems:
        from .pair_bazi import BAZI_PAIR_LAYERS, expanded_bazi_facts
        if not bazi_layers or set(bazi_layers) - BAZI_PAIR_LAYERS:
            raise ValueError("未知或空的八字合盘资料层")
        if "branches" in bazi_layers:
            result.extend(_bazi_interactions(pair, topic=topic, facts_only=True))
        result.extend(expanded_bazi_facts(pair, bazi_layers, year_range))
    if "vedic" in systems:
        result.extend(_vedic_overlays(pair, topic=topic, facts_only=True))
    return result


def analyze_pair(
    pair: PairChartBundle,
    *,
    as_of: date | None = None,
    topic: str = "relationship",
) -> PairAssessment:
    """生成双方主题合盘结果；所有结论均由 PairEvidence 支撑。"""
    if topic not in {"relationship", "collaboration", "property", "children"}:
        raise ValueError("合盘 topic 必须是 relationship、collaboration、property 或 children")
    observed = as_of or date.today()
    evidence = _natal_context(pair, topic)
    interactions = [
        *(
            _bazi_interactions(pair, topic=topic)
        ),
        *(
            _vedic_overlays(pair, topic=topic)
        ),
    ]
    evidence.extend(interactions)
    evidence.extend(_current_periods(pair, observed, topic=topic))
    if not evidence:
        evidence.append(PairEvidence(
            System.BAZI,
            "pair",
            f"双方原局未触发当前{_topic_label(topic)}合盘的明确合冲或宫位叠加规则",
            {"A": (ids.bz_branch("day"),), "B": (ids.bz_branch("day"),)},
            Polarity.NEUTRAL,
            0.6,
            "合盘规则·未过互动门",
        ))

    evidence = [_public_pair_evidence(item) for item in evidence]
    supportive = any(item.polarity is Polarity.POSITIVE for item in interactions)
    pressured = any(item.polarity is Polarity.NEGATIVE for item in interactions)
    status = "reconciled" if supportive and pressured else "converge" if supportive else "pressure" if pressured else "withheld"
    headline = _headline(topic, status)
    return PairAssessment(
        topic=topic,
        status=status,
        headline=headline,
        layers=_layers(topic),
        conditions=[
            _topic_condition(topic),
            _classification_condition(topic),
        ],
        evidence=evidence,
        as_of=observed,
    )


def _natal_context(pair: PairChartBundle, topic: str) -> list[PairEvidence]:
    """按主题提取双方原局；商业合作不借用亲密关系的单盘证据。"""
    from .analysis import analyze_bundle

    result: list[PairEvidence] = []
    for subject, bundle in (("A", pair.a), ("B", pair.b)):
        dimensions = (
            ("relationship", topic)
            if topic in {"property", "children"}
            else ("relationship",)
            if topic == "relationship" else
            ("career", "wealth")
        )
        validations = analyze_bundle(bundle, dimensions)
        for validation in validations:
            if topic in {"property", "children"}:
                label = "关系基础" if validation.dimension == "relationship" else _topic_label(topic)
                natal_label = f"{label}原局"
            else:
                label = "" if topic == "relationship" else f"（{'事业承接' if validation.dimension == 'career' else '财富承接'}）"
                natal_label = "原局" if topic == "relationship" else f"{_topic_label(topic)}原局{label}"
            bazi = next(
                (
                    item for item in validation.bazi.evidence
                    if (
                        (validation.dimension == "relationship" and ("妻星" in item.claim or "夫星" in item.claim))
                        or (topic == "collaboration" and validation.dimension == "career" and "环境" in item.claim)
                    )
                ),
                validation.bazi.evidence[0],
            )
            result.append(PairEvidence(
                System.BAZI,
                subject,
                f"{subject}方{natal_label}：{bazi.claim}",
                {subject: tuple(bazi.refs)},
                bazi.polarity,
                bazi.weight,
                bazi.source,
            ))
            if validation.vedic is not None:
                vedic = next(
                    (
                        item for item in validation.vedic.evidence
                        if (
                            (validation.dimension == "relationship" and "第七宫主" in item.claim)
                            or (topic == "collaboration" and validation.dimension == "career" and "第十宫主" in item.claim)
                        )
                    ),
                    validation.vedic.evidence[0],
                )
                result.append(PairEvidence(
                    System.VEDIC,
                    subject,
                    f"{subject}方{natal_label}：{vedic.claim}",
                    {subject: tuple(vedic.refs)},
                    vedic.polarity,
                    vedic.weight,
                    vedic.source,
                ))
    return result


def _bazi_interactions(
    pair: PairChartBundle,
    *,
    topic: str = "relationship",
    facts_only: bool = False,
) -> list[PairEvidence]:
    """比较双方四柱地支；亲密关系日支优先，合作主题不伪装成夫妻宫。"""
    result: list[PairEvidence] = []
    a = pair.a.bazi
    b = pair.b.bazi
    pairs = [("day", "day"), *(item for item in zip(_PILLARS, _PILLARS) if item != ("day", "day"))]
    if facts_only:
        from .precision import allows_fact, birth_precision
        pairs = [(left, right) for left in _PILLARS for right in _PILLARS
                 if (left != "hour" or allows_fact(birth_precision(a.birth), "hour_pillar"))
                 and (right != "hour" or allows_fact(birth_precision(b.birth), "hour_pillar"))]
    for left, right in pairs:
        relation = constants.branch_relation(a.branches[left], b.branches[right])
        if relation is None:
            continue
        polarity = Polarity.POSITIVE if relation == "六合" else Polarity.NEGATIVE
        emphasis = (
            (f"{_topic_label(topic)}核心（日支对日支）")
            if (left, right) == ("day", "day") else "背景互动"
        )
        result.append(PairEvidence(
            System.BAZI,
            "pair",
            (f"A方{_PILLAR_LABELS[left]}支{a.branches[left]}与B方{_PILLAR_LABELS[right]}支{b.branches[right]}形成{relation}"
             if facts_only else
             f"双方{_PILLAR_LABELS[left]}支与{_PILLAR_LABELS[right]}支形成{relation}，属于{emphasis}；需要结合现实承诺与分工而非单独定性"),
            {"A": (ids.bz_branch(left),), "B": (ids.bz_branch(right),)},
            polarity,
            1.0 if (left, right) == ("day", "day") else 0.65,
            "合盘规则·八字地支互动",
        ))
    return result


def _vedic_overlays(
    pair: PairChartBundle,
    *,
    topic: str = "relationship",
    facts_only: bool = False,
) -> list[PairEvidence]:
    """按主题保留方向性跨盘落点，不把合作落点写成亲密事实。"""
    result: list[PairEvidence] = []
    grahas, allowed_houses, positive_houses = {
        "relationship": (("moon", "venus", "mars"), {1, 4, 5, 7, 8, 12}, {1, 5, 7}),
        "property": (("moon", "venus", "jupiter", "saturn"), {2, 4, 8, 11, 12}, {2, 4, 11}),
        "children": (("moon", "jupiter", "venus"), {2, 4, 5, 8, 11}, {4, 5, 11}),
        "collaboration": (("mercury", "mars", "saturn"), {2, 6, 7, 8, 10, 11}, {2, 6, 10, 11}),
    }[topic]
    for subject, source, target in (("A", pair.a.vedic, pair.b.vedic), ("B", pair.b.vedic, pair.a.vedic)):
        target_subject = "B" if subject == "A" else "A"
        if "houses" not in source.available_scope or "houses" not in target.available_scope:
            continue
        for graha in grahas:
            placement = source.grahas.get(graha)
            if not placement:
                continue
            house = _relative_house(target.lagna_rasi, str(placement.get("rasi", "")))
            if house == 0 or (not facts_only and house not in allowed_houses):
                continue
            polarity = Polarity.POSITIVE if house in positive_houses else Polarity.NEGATIVE
            result.append(PairEvidence(
                System.VEDIC,
                subject,
                (f"{subject}方{_GRAHA_LABELS[graha]}落入{target_subject}方本命第{house}宫（以{target_subject}方上升为第一宫的整宫制）"
                 if facts_only else
                 f"{subject}方{_GRAHA_LABELS[graha]}落入对方第{house}宫，互动主题偏向{_HOUSE_THEMES[house]}；"
                 f"这是{_topic_label(topic)}接触点，不是事件结论"),
                {
                    subject: (ids.vd_graha(graha),),
                    target_subject: (ids.vd_house(house),),
                },
                polarity,
                0.8 if house in {5, 7, 8} else 0.6,
                "合盘规则·D1 跨盘宫位叠加",
            ))
            if not facts_only and len(result) >= 8:
                return result
    return result


def _current_periods(
    pair: PairChartBundle,
    observed: date,
    *,
    topic: str = "relationship",
) -> list[PairEvidence]:
    """保留双方当前大运／dasha 的背景，不把它们当作主题事件。"""
    result: list[PairEvidence] = []
    moment = datetime.combine(observed, datetime.min.time())
    for subject, bundle in (("A", pair.a), ("B", pair.b)):
        dayun = next((item for item in bundle.bazi.da_yun if item.start_date <= moment <= item.end_date), None)
        if dayun is not None:
            result.append(PairEvidence(
                System.BAZI,
                subject,
                f"{subject}方当前处于{dayun.pillar}大运，作为{_topic_label(topic)}中的现实责任背景",
                {subject: (ids.bz_dayun(dayun.index),)},
                Polarity.NEUTRAL,
                0.5,
                "合盘规则·当前大运背景",
            ))
        dasha = _active_dasha(bundle.vedic.dashas, moment)
        if dasha is not None:
            result.append(PairEvidence(
                System.VEDIC,
                subject,
                f"{subject}方当前进入{_GRAHA_LABELS.get(str(dasha['lord']), str(dasha['lord']))}主导的运期，"
                f"作为{_topic_label(topic)}中的时间背景而非独立事件信号",
                {subject: (str(dasha["id"]),)},
                Polarity.NEUTRAL,
                0.5,
                "合盘规则·当前 dasha 背景",
            ))
    return result


def _active_dasha(periods: list[dict[str, Any]], moment: datetime) -> dict[str, Any] | None:
    for maha in periods:
        for candidate in (maha, *maha.get("subperiods", ())):
            start, end = candidate.get("start"), candidate.get("end")
            if isinstance(start, datetime) and isinstance(end, datetime) and start <= moment <= end:
                return candidate
    return None


def _relative_house(lagna_rasi: str, planet_rasi: str) -> int:
    try:
        return (ids.RASIS.index(planet_rasi) - ids.RASIS.index(lagna_rasi)) % 12 + 1
    except ValueError:
        return 0


_HOUSE_THEMES = {
    1: "自我表达", 2: "资源与价值", 4: "居住与安全感",
    5: "情感表达与共同创造", 6: "分工、流程与问题处理",
    7: "承诺与一对一合作", 8: "共同资源与危机处理",
    10: "职责、位置与交付", 11: "平台、所得与团队支持",
    12: "距离、边界与幕后付出",
}


def _topic_label(topic: str) -> str:
    return {
        "relationship": "亲密关系",
        "collaboration": "商业合作",
        "property": "共同置业",
        "children": "共同养育",
    }[topic]


def _topic_condition(topic: str) -> str:
    if topic == "relationship":
        return "未同时满足双方关系基础、现实承诺和持续行为时，不升级为结婚、分手等事件。"
    if topic == "collaboration":
        return "未同时满足双方事业／财富承接、明确分工和持续交付时，不升级为签约、拆伙或盈利事件。"
    if topic == "property":
        return "共同置业只评估双方对居住、资源与权责的承接；不从盘面断言买房时间、产权或价格。"
    return "共同养育只评估双方对照料、资源与长期责任的承接；不从盘面断言怀孕、生产、数量或性别。"


def _public_pair_evidence(item: PairEvidence) -> PairEvidence:
    """合盘页是用户界面，不能把分盘或运期内部缩写直接当解释。"""
    source_labels = {
        "合盘规则·D1 跨盘宫位叠加": "跨盘互动 · 宫位接触",
        "合盘规则·当前 dasha 背景": "当前阶段 · 时间背景",
        "合盘规则·八字地支互动": "双方结构 · 地支互动",
        "合盘规则·当前大运背景": "当前阶段 · 现实任务背景",
    }
    source = source_labels.get(item.source)
    if source is None and item.source.startswith("子平法·"):
        source = "八字原局 · 主题结构"
    if source is None and item.source.startswith("BPHS·"):
        source = "吠陀原局 · 主题承接"
    if source is None and item.source.startswith(("K.N. Rao·", "Jaimini·", "Parashara ")):
        source = "吠陀原局 · 主题承接"
    claim = user_language(item.claim)
    for technical, readable in {**_GRAHA_LABELS, **_DIGNITY_LABELS}.items():
        claim = re.sub(rf"(?<![A-Za-z]){re.escape(technical)}(?![A-Za-z])", readable, claim)
    claim = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", claim)
    return replace(
        item,
        claim=claim,
        source=source or user_language(item.source),
    )


def _classification_condition(topic: str) -> str:
    if topic in {"relationship", "collaboration"}:
        return "同一信号可能落在亲密关系或商业合作，必须结合本次主题与现实事件分类。"
    return "联合承接只说明双方如何共同处理这项责任，不等于该事件必然发生。"


def _headline(topic: str, status: str) -> str:
    labels = {
        "relationship": {
            "reconciled": "双方存在真实的吸引入口，同时也有需要长期处理的摩擦点。",
            "converge": "双方原局对亲密关系形成相互接住的入口，但仍须用现实承诺核验。",
            "pressure": "双方互动的受力信号先于顺滑感显现，关系质量取决于边界和问题处理。",
            "withheld": "当前资料只形成亲密关系背景互动，尚未达到把关系写成明确事件的门槛。",
        },
        "collaboration": {
            "reconciled": "双方在商业合作中存在真实的协作入口，同时也有需要长期处理的分工摩擦点。",
            "converge": "双方原局对商业合作形成相互接住的入口，但仍须用分工和交付核验。",
            "pressure": "双方协作的受力信号先于顺滑感显现，合作质量取决于边界和问题处理。",
            "withheld": "当前资料只形成商业合作背景互动，尚未达到把合作写成明确事件的门槛。",
        },
        "property": {
            "reconciled": "双方对共同置业有承接入口，也有需要提前拆清的资源与权责摩擦。",
            "converge": "双方对共同置业形成承接入口，但必须用现金流、权属与维护责任核验。",
            "pressure": "共同置业的资源与责任压力先于顺滑感显现，关键在于边界和退出条件。",
            "withheld": "当前资料只形成共同置业背景互动，尚未达到联合承接判断的门槛。",
        },
        "children": {
            "reconciled": "双方对共同养育有投入入口，也有需要提前处理的照料与资源摩擦。",
            "converge": "双方对共同养育形成承接入口，但必须用时间、照料分工与资源安排核验。",
            "pressure": "共同养育的责任压力先于顺滑感显现，关键在于分工、支持和恢复边界。",
            "withheld": "当前资料只形成共同养育背景互动，尚未达到联合承接判断的门槛。",
        },
    }
    return labels[topic][status]


def _layers(topic: str) -> dict[str, str]:
    if topic == "relationship":
        return {
            "natal": "先看双方各自的关系承诺与受力，不以一方盘面代替另一方。",
            "current": "当前运势只作为压力或资源背景，不单独创造关系事件。",
            "overlay": "跨盘接触说明互动落点，必须再由现实责任、时间和共同决策确认。",
        }
    if topic == "property":
        return {
            "natal": "先看双方关系基础，再看各自对居住、资源与固定资产的承接，不以一方盘面代替另一方。",
            "current": "当前运势只作为现金流、任务量与责任背景，不单独创造买房或产权事件。",
            "overlay": "跨盘接触说明共同资源与居住落点，必须再由出资、权属、维护和退出条件确认。",
        }
    if topic == "children":
        return {
            "natal": "先看双方关系基础，再看各自对养育、教学与长期责任的承接，不以一方盘面代替另一方。",
            "current": "当前运势只作为时间、资源与照料压力背景，不单独创造生育事件。",
            "overlay": "跨盘接触说明共同照料与资源落点，必须再由现实分工、支持网络和恢复边界确认。",
        }
    return {
        "natal": "先看双方各自的事业承接、资源边界与协作方式，不借用亲密关系结论。",
        "current": "当前运势只作为任务量、资源和承接背景，不单独创造签约或拆伙事件。",
        "overlay": "跨盘接触说明分工落点，必须再由权责、账目、交付和退出条件确认。",
    }
