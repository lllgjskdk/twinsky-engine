"""关系主题的八字 × 吠陀合参规则。

八字按性别取配偶星并检查夫妻宫受力；吠陀先以 D1 第七宫立案，
再用 D9 确认长期承接质量。不根据盘面断言结婚、离婚、出轨或伴侣隐私。
"""

from __future__ import annotations

from twinsky_engine import constants, ids
from twinsky_engine.bazi import populate_shi_shen
from twinsky_engine.rao import assess_topic, relationship_topic, signal_text
from twinsky_engine.schema import (
    ChartBundle,
    Confidence,
    CrossStatus,
    CrossValidation,
    DeepInsight,
    DimensionResult,
    Evidence,
    InsightKind,
    Polarity,
    System,
    TimePrecision,
)

_THREE_PENALTY = frozenset({"寅", "巳", "申"})
_EXALTED = {
    "sun": "aries", "moon": "taurus", "mars": "capricorn", "mercury": "virgo",
    "jupiter": "cancer", "venus": "pisces", "saturn": "libra",
}
_DEBILITATED = {
    "sun": "libra", "moon": "scorpio", "mars": "cancer", "mercury": "pisces",
    "jupiter": "capricorn", "venus": "virgo", "saturn": "aries",
}
_OWN_RASIS = {
    "sun": {"leo"}, "moon": {"cancer"}, "mars": {"aries", "scorpio"},
    "mercury": {"gemini", "virgo"}, "jupiter": {"sagittarius", "pisces"},
    "venus": {"taurus", "libra"}, "saturn": {"capricorn", "aquarius"},
}
_HOUSE_THEMES = {
    1: "自我定位", 2: "家庭与共同资源", 3: "沟通与共同行动",
    4: "居住与安全感", 5: "情感表达与共同创造", 6: "日常分工与问题处理",
    7: "承诺与一对一合作", 8: "共同资产、信任与危机处理", 9: "价值观与跨地域经验",
    10: "职业角色与公共责任", 11: "圈层、长期目标与共同收益", 12: "距离、幕后付出与边界",
}
_GRAHA_NAMES = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星", "rahu": "罗睺", "ketu": "计都",
}


def analyze_relationship(bundle: ChartBundle) -> CrossValidation:
    """输出关系进入、过程张力与长期承接的单一合参判断。"""
    return _reconcile_relationship(_bazi_relationship(bundle), _vedic_relationship(bundle))


def relationship_deep_insight(bundle: ChartBundle) -> DeepInsight | None:
    """将关系拆成进入、过程受力、长期承接和现实检验四层。"""
    if bundle.vedic.birth.precision is not TimePrecision.EXACT:
        return None
    bazi = _bazi_relationship(bundle)
    vedic = _vedic_relationship(bundle)
    spouse = next(
        (item for item in bazi.evidence if any(label in item.claim for label in ("妻星", "夫星", "配偶星"))),
        bazi.evidence[0],
    )
    pressure = next(
        (item for item in bazi.evidence if any(label in item.claim for label in ("三刑", "六冲", "六害", "夫妻宫与他支"))),
        None,
    )
    seventh_lord = next(item for item in vedic.evidence if "第七宫主" in item.claim)
    d1_entry = next((item for item in vedic.evidence if "罗睺落第七宫" in item.claim), None)
    if d1_entry is None:
        d1_entry = next((item for item in vedic.evidence if "第七宫有" in item.claim), None)
    d9 = next(
        (item for item in vedic.evidence if any(label in item.claim for label in ("D9 入旺", "D9 入庙", "D9 落陷", "D9 为常态"))),
        None,
    )
    entry = (
        "配偶星透干，对象与承诺议题较易在现实互动中显性出现"
        if "透干" in spouse.claim else
        "配偶星主要藏于地支或不显，关系议题更需通过长期互动和时间轴核验"
    )
    seventh_lord_house = int(bundle.vedic.grahas[str(bundle.vedic.houses[7]["lord"])]["house"])
    entry += f"；D1 把长期承接连接到{_HOUSE_THEMES[seventh_lord_house]}"
    if d1_entry is not None and "罗睺落第七宫" in d1_entry.claim:
        entry += "；罗睺使关系入口、对象背景或承诺方式带有需要另行核验的非典型变量"
    elif d1_entry is not None:
        entry += "；第七宫有行星直接参与，关系入口在 D1 中较显性"
    if pressure is not None:
        process = f"{pressure.claim}，过程中应优先检查节奏、边界、责任与共同决策"
    else:
        process = "未见当前规则的强冲害刑，但仍需通过责任和共同决策检验关系质量"
    if d9 is not None:
        if any(label in d9.claim for label in ("D9 入旺", "D9 入庙")):
            long_term = "D9 对 D1 的长期承接给出支持，归宿质量可以高于短期磨合体验"
        elif "D9 落陷" in d9.claim:
            long_term = "D9 提示长期承接需要更多现实建设，不能用短期吸引代替稳定性验证"
        else:
            long_term = "D9 不额外放大或否定 D1，长期质量主要由现实责任和边界决定"
    else:
        long_term = "D9 未提供当前规则可识别的强弱加减，不扩大长期结论"
    evidence = [
        Evidence(spouse.system, spouse.claim, spouse.refs[:4], spouse.polarity, spouse.weight, spouse.source),
        *(
            [Evidence(pressure.system, pressure.claim, pressure.refs[:4], pressure.polarity, pressure.weight, pressure.source)]
            if pressure is not None else []
        ),
        *(
            [Evidence(
                d1_entry.system, d1_entry.claim, d1_entry.refs[:4],
                d1_entry.polarity, d1_entry.weight, d1_entry.source,
            )]
            if d1_entry is not None else []
        ),
        Evidence(
            seventh_lord.system, seventh_lord.claim, seventh_lord.refs[:4],
            seventh_lord.polarity, seventh_lord.weight, seventh_lord.source,
        ),
        *(
            [Evidence(d9.system, d9.claim, d9.refs[:4], d9.polarity, d9.weight, d9.source)]
            if d9 is not None else []
        ),
    ]
    return DeepInsight(
        dimension="relationship_pattern",
        title="关系运作：进入、受力、承接与现实检验",
        statement=(
            f"进入方式：{entry}。过程受力：{process}。长期承接：{long_term}。"
            "现实检验：持续责任、边界、资源分配和共同决策能力必须同时成立。"
            "这些是关系运作条件，不是伴侣画像或婚姻事件预言。"
        ),
        kind=InsightKind.HYPOTHESIS,
        confidence=Confidence.HIGH,
        verification_questions=[
            "重要关系更常通过日常相处逐步显现，还是以较强烈、较快的方式进入？",
            "关系里反复出现的问题，更接近节奏、距离、金钱、责任，还是决策权？",
            "对方的承诺是否能在三至六个月里持续落到行动、时间和资源安排上？",
        ],
        advice=[
            "在加深承诺前，分别谈清时间、责任、金钱、边界和冲突处理。",
            "用一段持续行为而非单次情绪高点检验承诺质量。",
            "不符合的入口、受力或长期承接描述应分开标记为反例，不用其他层的“准”覆盖。",
        ],
        evidence=evidence,
    )


def _bazi_relationship(bundle: ChartBundle) -> DimensionResult:
    """按性别取配偶星，并检查夫妻宫的合、冲、害与三刑。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    spouse_ref = ids.bz_branch("day")
    evidence = [Evidence(
        System.BAZI, "日支为夫妻宫，作为关系主题的基准位置", [spouse_ref],
        Polarity.NEUTRAL, 1.0, "子平法·日支夫妻宫",
    )]

    spouse_gods = _spouse_gods(chart.birth.gender)
    spouse_refs = _refs_by_ten_gods(chart.shi_shen, spouse_gods)
    exposed_ids = {ids.bz_stem(pillar) for pillar in ("year", "month", "hour")}
    exposed_refs = [ref for ref in spouse_refs if ref in exposed_ids]
    if spouse_refs:
        present_gods = list(dict.fromkeys(chart.shi_shen[ref] for ref in spouse_refs))
        visibility = (
            "透干，关系对象与承诺议题较显性"
            if exposed_refs else
            "仅藏于地支，需在现实互动与时间轴中才更易显现"
        )
        ordered_refs = [*exposed_refs, *(ref for ref in spouse_refs if ref not in exposed_refs)]
        evidence.append(Evidence(
            System.BAZI,
            f"{_spouse_label(chart.birth.gender)}见{'、'.join(present_gods)}，{visibility}",
            ordered_refs[:4], Polarity.NEUTRAL, 1.0,
            "子平法·男命财星女命官杀为配偶星",
        ))
    else:
        evidence.append(Evidence(
            System.BAZI,
            f"本命十神位置未见可直接识别的{_spouse_label(chart.birth.gender)}，需以夫妻宫与时间轴补足",
            [spouse_ref], Polarity.NEUTRAL, 0.7, "子平法·配偶星透藏",
        ))

    interactions = _day_palace_interactions(chart.branches)
    if interactions:
        kinds = list(dict.fromkeys(item[0] for item in interactions))
        evidence.append(Evidence(
            System.BAZI,
            f"夫妻宫与他支形成{'、'.join(kinds)}，关系议题会同时牵动其他生活领域",
            [spouse_ref, *(item[2] for item in interactions[:3])],
            Polarity.POSITIVE if set(kinds) == {"六合"} else Polarity.NEGATIVE,
            0.9, "渊海子平·地支六合冲害",
        ))

    penalty_refs = [
        ids.bz_branch(pillar) for pillar in ("year", "month", "day", "hour")
        if chart.branches[pillar] in _THREE_PENALTY
    ]
    has_three_penalty = set(chart.branches.values()) >= _THREE_PENALTY
    if has_three_penalty:
        evidence.append(Evidence(
            System.BAZI, "寅巳申三刑齐见，夫妻宫处于反复受力的结构",
            penalty_refs[:4], Polarity.NEGATIVE, 1.0, "渊海子平·寅巳申三刑",
        ))

    pressure = has_three_penalty or any(item[0] in {"六冲", "六害"} for item in interactions)
    visibility = "显性参与" if exposed_refs else "以隐性或阶段性方式参与"
    verdict = (
        f"{_spouse_label(chart.birth.gender)}{visibility}；"
        f"夫妻宫{'有冲害刑的边界与节奏压力' if pressure else '未见当前规则的强冲害刑'}"
    )
    return DimensionResult(
        "relationship", System.BAZI, verdict,
        -0.2 if pressure else 0.15 if interactions else 0.0,
        Confidence.HIGH if chart.birth.gender.lower() in {"male", "female"} else Confidence.MEDIUM,
        evidence,
    )


def _vedic_relationship(bundle: ChartBundle) -> DimensionResult:
    """以 D1 第七宫立案，以 D9 尊贵度与 Vargottama 确认长期承接。"""
    chart = bundle.vedic
    if chart.birth.precision is not TimePrecision.EXACT or "houses" not in chart.available_scope:
        return DimensionResult(
            "relationship", System.VEDIC, "出生时间精度不足，关系宫位与分盘判断已关闭",
            0.0, Confidence.LOW, [Evidence(
                System.VEDIC, "仅保留九曜位置，不能据此判断第七宫或 D9",
                [ids.vd_graha("moon")], Polarity.NEUTRAL, 0.5, "PROJECT.md·时间精度降级",
            )],
        )

    rao = assess_topic(chart, relationship_topic(chart.birth.gender))
    seventh_lord = str(chart.houses[7]["lord"])
    seventh_lord_house = int(chart.grahas[seventh_lord]["house"])
    seventh_lord_ref = ids.vd_graha(seventh_lord)
    evidence = [Evidence(
        System.VEDIC,
        f"第七宫主{_GRAHA_NAMES[seventh_lord]}落第{seventh_lord_house}宫，关系长期承接与{_HOUSE_THEMES[seventh_lord_house]}相连",
        [ids.vd_house(7), seventh_lord_ref, ids.vd_house(seventh_lord_house)],
        Polarity.NEUTRAL, 1.0, "BPHS·D1 第七宫主落宫",
    )]

    seventh_grahas = [name for name, graha in chart.grahas.items() if int(graha["house"]) == 7]
    if seventh_grahas:
        evidence.append(Evidence(
            System.VEDIC,
            f"第七宫有{'、'.join(_GRAHA_NAMES[item] for item in seventh_grahas)}直接参与，关系议题在 D1 中有明确行星承诺",
            [ids.vd_house(7), *(ids.vd_graha(item) for item in seventh_grahas[:3])],
            Polarity.NEUTRAL, 0.9, "BPHS·D1 第七宫行星",
        ))

    rahu = chart.grahas["rahu"]
    if int(rahu["house"]) == 7:
        evidence.append(Evidence(
            System.VEDIC, "罗睺落第七宫，关系进入方式或对象背景带有非典型变量",
            [ids.vd_house(7), ids.vd_graha("rahu")], Polarity.NEGATIVE, 1.0,
            "BPHS·罗睺第七宫",
        ))

    darakaraka = chart.karakas.get("Darakaraka")
    if darakaraka is not None:
        evidence.append(Evidence(
            System.VEDIC, "Darakaraka 指向配偶主题的行星原型",
            [str(darakaraka["id"])], Polarity.NEUTRAL, 0.9, "Jaimini·Chara Karaka",
        ))
    natural_karakas = _relationship_karakas(chart.birth.gender)
    evidence.append(Evidence(
        System.VEDIC,
        f"{'、'.join(_GRAHA_NAMES[item] for item in natural_karakas)}作为关系承接的自然指示星，需与第七宫主共同观察",
        [ids.vd_graha(item) for item in natural_karakas], Polarity.NEUTRAL, 0.8,
        "Parashara 传统·关系自然指示星",
    ))

    d9_dignity = "unavailable"
    d9_lord = chart.vargas.get("d9", {}).get("grahas", {}).get(seventh_lord)
    if d9_lord is not None:
        d9_lagna_rasi = str(chart.vargas["d9"]["lagna"]["rasi"])
        d9_lord_rasi = str(d9_lord["rasi"])
        d9_house = (ids.RASIS.index(d9_lord_rasi) - ids.RASIS.index(d9_lagna_rasi)) % 12 + 1
        d9_dignity = _dignity(seventh_lord, d9_lord_rasi)
        dignity_label = {
            "exalted": "入旺", "own": "入庙", "debilitated": "落陷", "neutral": "为常态尊贵度",
        }[d9_dignity]
        evidence.append(Evidence(
            System.VEDIC,
            f"D1 第七宫主在 D9 {dignity_label}，用于确认长期承接力而不单独创造结论",
            [ids.vd_house(7), seventh_lord_ref, ids.vd_house(d9_house, "d9")],
            Polarity.POSITIVE if d9_dignity in {"exalted", "own"} else Polarity.NEGATIVE if d9_dignity == "debilitated" else Polarity.NEUTRAL,
            0.95, "BPHS·D1 主题与 Navamsa 分盘力量",
        ))
        if chart.lagna_rasi == d9_lagna_rasi:
            evidence.append(Evidence(
                System.VEDIC,
                "D1 与 D9 上升同星座（Vargottama Lagna），自我定位与长期承诺层的表达更一致",
                [ids.vd_lagna(), ids.vd_house(1), ids.vd_house(1, "d9")],
                Polarity.POSITIVE, 0.9, "BPHS·Vargottama",
            ))

    d9_clause = {
        "exalted": "D9 强化长期承接力", "own": "D9 支持长期承接力",
        "debilitated": "D9 提示长期承接需额外现实建设", "neutral": "D9 不额外放大或否定 D1 承诺",
        "unavailable": "D9 未可用",
    }[d9_dignity]
    verdict = f"第七宫主把关系连接到{_HOUSE_THEMES[seventh_lord_house]}；{d9_clause}"
    if int(rahu["house"]) == 7:
        verdict += "；罗睺使关系入口或对象背景带有非典型变量"
    evidence.extend(rao.d1.evidence)
    evidence.extend(rao.d1.afflictions)
    evidence.extend(rao.evidence)
    verdict += (
        "；D1 关系承诺成立" if rao.d1.promise else
        "；D1 关系承诺门未通过，D9 不参与立案"
    )
    verdict += f"；{signal_text(rao.signal)}"
    score = 0.25 if d9_dignity in {"exalted", "own"} else -0.2 if d9_dignity == "debilitated" else -0.05 if int(rahu["house"]) == 7 else 0.0
    return DimensionResult(
        "relationship", System.VEDIC, verdict, score, Confidence.HIGH, evidence,
        rule_trace=rao,
    )


def _reconcile_relationship(bazi: DimensionResult, vedic: DimensionResult) -> CrossValidation:
    """按过程张力与长期承接两层整合，不把分歧丢给用户。"""
    bazi_pressure = any(any(marker in item.claim for marker in ("三刑", "六冲", "六害")) for item in bazi.evidence)
    bazi_support = any("透干" in item.claim or "六合" in item.claim for item in bazi.evidence)
    vedic_rahu = any("罗睺落第七宫" in item.claim for item in vedic.evidence)
    # Vargottama Lagna 只说明自我定位的一致性，不能替代第七宫主在
    # D9 的尊贵度；否则会把“上升同座”误翻译成婚姻长期支持。
    vedic_support = any(
        "D1 第七宫主在 D9 入旺" in item.claim
        or "D1 第七宫主在 D9 入庙" in item.claim
        for item in vedic.evidence
    )
    vedic_pressure = any("D9 落陷" in item.claim for item in vedic.evidence)
    evidence = _decisive_cross_evidence(bazi, vedic)

    if (bazi_pressure or vedic_rahu or vedic_pressure) and vedic_support:
        return CrossValidation(
            "relationship", CrossStatus.RECONCILED,
            "D1 与八字说明关系进入和磨合的张力；D9 补充长期兑现质量。",
            bazi, vedic,
            "关系更可能以非典型入口或反复磨合展开；在边界、节奏与现实条件经得起检验时，长期稳定性可以高于过程体验。",
            ["不把短期强烈吸引等同于长期承诺", "以持续责任、边界和共同决策作为落定条件"], evidence,
        )
    if bazi_support and vedic_support:
        return CrossValidation(
            "relationship", CrossStatus.CONVERGE,
            "八字配偶星／夫妻宫与 D1–D9 长期承接信号同向。",
            bazi, vedic,
            "关系不只有短期吸引信号，也具备进入长期建设的结构条件；仍要以责任、边界和共同决策能力检验。",
            ["观察对方是否持续承担而非只在情绪高点承诺"], evidence,
        )
    if bazi_pressure and (vedic_rahu or vedic_pressure):
        return CrossValidation(
            "relationship", CrossStatus.CONVERGE,
            "两盘都指向关系节奏、边界或对象选择需要更高的现实校验。",
            bazi, vedic,
            "关系张力更容易在节奏、边界、距离或承诺方式上出现；宜把观察期和退出条件前置。",
            ["不从盘面断言离婚、出轨或具体伴侣事件"], evidence,
        )
    return CrossValidation(
        "relationship", CrossStatus.COMPLEMENT,
        "两盘分别说明关系对象如何显现、承诺在哪个现实场域落地。",
        bazi, vedic,
        "先看对象与承诺如何进入，再用 D9 和时间轴检查长期承接，不因单一吉凶符号定论。",
        ["以沟通、责任、资源和边界四项现实指标持续核验"], evidence,
    )


def _refs_by_ten_gods(shi_shen: dict[str, str], ten_gods: tuple[str, ...]) -> list[str]:
    """按透干、月令藏干、他支藏干排序配偶星位置。"""
    ordered = [
        *(ids.bz_stem(pillar) for pillar in ("month", "hour", "year")),
        *(ids.bz_hidden("month", layer) for layer in ("benqi", "zhongqi", "yuqi")),
        *(ids.bz_hidden(pillar, layer) for pillar in ("day", "hour", "year") for layer in ("benqi", "zhongqi", "yuqi")),
    ]
    return [item for item in ordered if shi_shen.get(item) in ten_gods]


def _spouse_gods(gender: str) -> tuple[str, ...]:
    """男命取正偏财，女命取正官七杀；未知性别保留两组候选。"""
    if gender.lower() == "male":
        return ("正财", "偏财")
    if gender.lower() == "female":
        return ("正官", "七杀")
    return ("正财", "偏财", "正官", "七杀")


def _spouse_label(gender: str) -> str:
    """性别未知时不伪装成已选定传统配偶星。"""
    return {"male": "妻星", "female": "夫星"}.get(gender.lower(), "配偶星候选")


def _day_palace_interactions(branches: dict[str, str]) -> list[tuple[str, str, str]]:
    """返回夫妻宫与年月时支的决定性地支关系。"""
    day_branch = branches["day"]
    result: list[tuple[str, str, str]] = []
    for pillar in ("month", "hour", "year"):
        relation = constants.branch_relation(day_branch, branches[pillar])
        if relation is not None:
            result.append((relation, pillar, ids.bz_branch(pillar)))
    return result


def _relationship_karakas(gender: str) -> tuple[str, ...]:
    """传统性别指示与通用金星并用，未知性别不做单选。"""
    if gender.lower() == "female":
        return ("jupiter", "venus")
    if gender.lower() == "male":
        return ("venus",)
    return ("venus", "jupiter")


def _dignity(graha: str, rasi: str) -> str:
    """只对经典七曜判断入旺、入庙与落陷，交点不强行套用。"""
    if _EXALTED.get(graha) == rasi:
        return "exalted"
    if rasi in _OWN_RASIS.get(graha, set()):
        return "own"
    if _DEBILITATED.get(graha) == rasi:
        return "debilitated"
    return "neutral"


def _decisive_cross_evidence(bazi: DimensionResult, vedic: DimensionResult) -> list[Evidence]:
    """合参优先保留真正解决分歧的张力与承接证据。"""
    bazi_item = _first_matching_evidence(
        bazi.evidence,
        ("三刑", "六冲", "六害", "透干", "六合"),
    )
    vedic_item = _first_matching_evidence(
        vedic.evidence,
        ("D9 入旺", "D9 入庙", "D9 落陷", "Vargottama", "罗睺落第七宫", "第七宫主"),
    )
    return [
        Evidence(System.BAZI, bazi_item.claim, bazi_item.refs[:4], bazi_item.polarity, bazi_item.weight, "合参规则·八字关系决定证据"),
        Evidence(System.VEDIC, vedic_item.claim, vedic_item.refs[:4], vedic_item.polarity, vedic_item.weight, "合参规则·D1–D9 关系决定证据"),
    ]


def _first_matching_evidence(evidence: list[Evidence], markers: tuple[str, ...]) -> Evidence:
    """按决策优先级取第一条命中证据，否则回退至最高分量。"""
    for marker in markers:
        matched = next((item for item in evidence if marker in item.claim), None)
        if matched is not None:
            return matched
    return max(evidence, key=lambda item: item.weight)
