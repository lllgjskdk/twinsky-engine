"""财富路径的八字 × 印占合参规则。"""

from __future__ import annotations

from datetime import date, datetime

from twinsky_engine import ids
from twinsky_engine.bazi import populate_shi_shen
from twinsky_engine.rao import WEALTH_TOPIC, assess_topic, signal_text
from twinsky_engine.vedic import verified_strength_ratio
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
)

_FINANCE_GODS = frozenset({"正财", "偏财"})
_OUTPUT_GODS = frozenset({"食神", "伤官"})
_PEER_GODS = frozenset({"比肩", "劫财"})
_DUSTHANA_HOUSES = frozenset({6, 8, 12})
_SAV_SUPPORT_THRESHOLD = 28
_HOUSE_THEMES = {
    1: "个人能力与自主经营", 2: "积蓄、知识与表达", 3: "技能、传播与主动开拓",
    4: "固定基础与家庭资源", 5: "判断、教育与创造", 6: "服务、竞争与持续成本",
    7: "客户、合作与契约", 8: "风险、共同资产与长期配置", 9: "专业信用与跨地域机会",
    10: "职业位置与公共成果", 11: "平台、人脉与规模化所得", 12: "长期投入、跨境与耗散管理",
}
_GRAHA_NAMES = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星", "rahu": "罗睺", "ketu": "计都",
}


_CYCLE_THEMES = {
    "正财": "持续交付、客户需求与现实资源安排",
    "偏财": "项目机会、连接与资源调度",
    "食神": "稳定输出、表达与经验转化",
    "伤官": "改进、突破与问题重构",
    "正官": "职责、资格与组织标准",
    "七杀": "竞争、时限与高压决策",
    "正印": "学习、资质与支持系统",
    "偏印": "研究、转换路径与非标准方法",
    "比肩": "自主承担、同侪协作与个人定位",
    "劫财": "竞争、合作分配与边界",
}


def analyze_wealth(bundle: ChartBundle) -> CrossValidation:
    """区分资源来源、转化路径、积累条件与耗散边界。"""
    bazi = _bazi_wealth(bundle)
    vedic = _vedic_wealth(bundle)
    chart = bundle.bazi
    finance_refs = _refs_for_gods(chart.shi_shen, _FINANCE_GODS)
    output_refs = _refs_for_gods(chart.shi_shen, _OUTPUT_GODS)
    peer_refs = _refs_for_gods(chart.shi_shen, _PEER_GODS)
    exposed_refs = {ids.bz_stem(pillar) for pillar in ("year", "month", "hour")}
    exposed_finance = [ref for ref in finance_refs if ref in exposed_refs]
    exposed_output = [ref for ref in output_refs if ref in exposed_refs]
    exposed_peers = [ref for ref in peer_refs if ref in exposed_refs]

    vedic_pressure = False
    sav_support = False
    lord_houses: list[int] = []
    lord_ratios: list[float] = []
    scores: list[int] = []
    if "houses" in bundle.vedic.available_scope:
        lords = [str(bundle.vedic.houses[number]["lord"]) for number in (2, 11)]
        lord_houses = [int(bundle.vedic.grahas[lord]["house"]) for lord in lords]
        lord_ratios = [
            ratio for lord in lords
            if (ratio := verified_strength_ratio(bundle.vedic, lord)) is not None
        ]
        vedic_pressure = any(house in _DUSTHANA_HOUSES for house in lord_houses)
        scores = _wealth_sav_scores(bundle)
        sav_support = bool(scores) and sum(scores) / len(scores) >= _SAV_SUPPORT_THRESHOLD

    bazi_support = bool(finance_refs and output_refs)
    bazi_pressure = bool(finance_refs and peer_refs)
    if (bazi_support and sav_support) or (bazi_pressure and vedic_pressure):
        status = CrossStatus.CONVERGE
        relation = "两盘对资源承接条件给出同方向信号"
    else:
        status = CrossStatus.RECONCILED
        relation = "八字侧重资源如何进入与分配，印占侧重积累通道落在哪些生活场域"

    if exposed_finance and exposed_output:
        source_judgment = "财星与食伤均透，资源机会和能力转化都较显性"
    elif bazi_support:
        source_judgment = "财星与食伤链条存在，但部分作用藏于地支，需靠长期交付才能显化"
    elif finance_refs:
        source_judgment = "资源机会可见，但需要用明确交付和长期能力把机会固化"
    else:
        source_judgment = "本命财星不以显性位置主导，财富更依赖阶段选择与现实能力积累"
    carrier_judgment = (
        f"积蓄与所得分别由{_HOUSE_THEMES[lord_houses[0]]}、"
        f"{_HOUSE_THEMES[lord_houses[1]]}承接"
        + (
            f"；已验证宫主平均力量比为{sum(lord_ratios) / len(lord_ratios):.2f}"
            if lord_ratios else ""
        )
        if lord_houses else
        "出生时间精度不足，不判断积蓄与所得的宫位承接场域"
    )
    if bazi_pressure or vedic_pressure:
        retention_judgment = "留存比获得更依赖合作分配、持续成本、风险暴露和退出条件的前置管理"
    elif sav_support:
        retention_judgment = "积累通道具备支持，但仍应以现金流、期限和风险上限检验"
    else:
        retention_judgment = "积累能力需要通过预算、资产隔离和稳定复利主动建立"
    sav_judgment = _sav_retention_judgment(scores)
    if exposed_peers:
        loss_judgment = "比劫透干，优先检查同侪合作、代为承担和权责不对称这些损失口"
    elif vedic_pressure:
        loss_judgment = "资源宫主连接六／八／十二宫，优先检查持续成本、共同资产与难以退出的承诺"
    else:
        loss_judgment = "未见当前规则的强压力组合，仍需为每个机会设定金额、期限和退出条件"

    return CrossValidation(
        dimension="wealth",
        status=status,
        note="财富合参分开观察来源、转化、积累与耗散，不把单一财星等同于资产结果。",
        resolution=(
            f"来源：收入与资源方面，{source_judgment}。承接：收入由{carrier_judgment}。"
            f"留存：净留存与资产沉淀方面，{retention_judgment}；{sav_judgment}。"
            f"损失边界：{loss_judgment}。{relation}。"
            "因此判断机会时，应同时回答“靠什么获得、由谁承接、怎样留下、最坏损失是多少”四个问题。"
        ),
        conditions=[
            "不得据此断言具体收入、资产规模、投资收益或必然破财",
            "合作、借贷与投资决策必须以真实现金流、书面权责和可承受损失核验",
            "区分收入增长、净资产增长与可自由支配时间；D2 只能细化 D1 第二／第十一宫已有承诺",
        ],
        bazi=bazi,
        vedic=vedic,
        evidence=[
            Evidence(
                system=System.BAZI,
                claim="财星、食伤与比劫的位置共同说明资源来源、转化和分配压力",
                refs=(finance_refs or [ids.bz_stem("day")])[:2] + (output_refs or peer_refs)[:2],
                polarity=Polarity.NEUTRAL,
                weight=1.0,
                source="子平法·财星、食伤与比劫",
            ),
            Evidence(
                system=System.VEDIC,
                claim="第二宫与第十一宫主及其 SAV 分数共同说明积累和所得通道",
                refs=vedic.highlight[:4],
                polarity=Polarity.NEUTRAL,
                weight=1.0,
                source="BPHS·第二宫十一宫与 Ashtakavarga",
            ),
        ],
    )


def _bazi_wealth(bundle: ChartBundle) -> DimensionResult:
    """使用既有十神表识别财源、转化链与分配压力。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    finance_refs = _refs_for_gods(chart.shi_shen, _FINANCE_GODS)
    output_refs = _refs_for_gods(chart.shi_shen, _OUTPUT_GODS)
    peer_refs = _refs_for_gods(chart.shi_shen, _PEER_GODS)
    evidence = [Evidence(
        system=System.BAZI,
        claim=(
            f"盘中有 {len(finance_refs)} 个财星位置，资源与现实回报是可观察主题"
            if finance_refs else
            "本命未见当前十神表可直接识别的财星位置，资源主题更依赖大运流年与现实路径"
        ),
        refs=finance_refs[:4] or [ids.bz_stem("day")],
        polarity=Polarity.NEUTRAL,
        weight=1.0,
        source="子平法·财星位置",
    )]
    clauses: list[str] = []
    exposed_refs = {ids.bz_stem(pillar) for pillar in ("year", "month", "hour")}
    if output_refs:
        visibility = "透干" if any(ref in exposed_refs for ref in output_refs) else "藏支"
        clauses.append(f"食伤{visibility}，提供从能力、表达或产品到资源的转化通道")
        evidence.append(Evidence(
            system=System.BAZI,
            claim=clauses[-1],
            refs=output_refs[:3],
            polarity=Polarity.POSITIVE,
            weight=0.85,
            source="子平法·食伤生财路径",
        ))
    if peer_refs:
        visibility = "透干" if any(ref in exposed_refs for ref in peer_refs) else "藏支"
        clauses.append(f"比劫{visibility}，提示合作分配、同侪竞争与资源边界需要制度化")
        evidence.append(Evidence(
            system=System.BAZI,
            claim=clauses[-1],
            refs=peer_refs[:3],
            polarity=Polarity.NEUTRAL,
            weight=0.8,
            source="子平法·比劫与财",
        ))
    base = "财星提供资源入口" if finance_refs else "财富不宜只从本命显性财星判断"
    verdict = f"{base}；" + ("；".join(clauses) if clauses else "需结合时间轴和真实现金流建立承接方式")
    score = 0.35 if finance_refs and output_refs else (0.1 if finance_refs else 0.0)
    return DimensionResult("wealth", System.BAZI, verdict, score, Confidence.HIGH, evidence)


def _vedic_wealth(bundle: ChartBundle) -> DimensionResult:
    """以二、十一宫主、宫内行星、SAV 与主星力量描述资源通道。"""
    chart = bundle.vedic
    if "houses" not in chart.available_scope:
        return DimensionResult(
            "wealth",
            System.VEDIC,
            "出生时间精度不足，财帛与所得宫判断已关闭",
            0.0,
            Confidence.LOW,
            [Evidence(
                system=System.VEDIC,
                claim="第二宫与第十一宫已按时间精度关闭",
                refs=[ids.vd_graha("venus")],
                polarity=Polarity.NEUTRAL,
                weight=0.5,
                source="PROJECT.md·时间精度降级",
            )],
        )

    rao = assess_topic(chart, WEALTH_TOPIC)
    evidence: list[Evidence] = []
    clauses: list[str] = []
    ratios: list[float] = []
    for number in (2, 11):
        lord = str(chart.houses[number]["lord"])
        house = int(chart.grahas[lord]["house"])
        ratio = verified_strength_ratio(chart, lord)
        if ratio is not None:
            ratios.append(ratio)
        clauses.append(
            f"第{number}宫主{_GRAHA_NAMES[lord]}落第{house}宫，"
            f"把{'积蓄' if number == 2 else '所得'}连接到{_HOUSE_THEMES[house]}"
        )
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=clauses[-1],
            refs=[ids.vd_house(number), ids.vd_graha(lord), ids.vd_house(house)],
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source=f"BPHS·第{number}宫主落宫",
        ))
    scores = _wealth_sav_scores(bundle)
    if scores:
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=f"第二宫与第十一宫所在星座 SAV 分别为 {scores[0]}、{scores[1]}，用于比较资源通道的相对支持度",
            refs=[ids.vd_house(2), ids.vd_house(11)],
            polarity=Polarity.POSITIVE if sum(scores) / len(scores) >= _SAV_SUPPORT_THRESHOLD else Polarity.NEUTRAL,
            weight=0.8,
            source="Ashtakavarga·Sarvashtakavarga",
        ))
    twelfth_lord = str(chart.houses[12]["lord"])
    twelfth_lord_house = int(chart.grahas[twelfth_lord]["house"])
    evidence.append(Evidence(
        system=System.VEDIC,
        claim=(
            f"第12宫主{_GRAHA_NAMES[twelfth_lord]}落第{twelfth_lord_house}宫，"
            f"耗散与长期投入管理连接到{_HOUSE_THEMES[twelfth_lord_house]}"
        ),
        refs=[ids.vd_house(12), ids.vd_graha(twelfth_lord), ids.vd_house(twelfth_lord_house)],
        polarity=Polarity.NEUTRAL,
        weight=0.8,
        source="BPHS·第十二宫主落宫",
    ))
    evidence.extend(rao.d1.evidence)
    evidence.extend(rao.d1.afflictions)
    evidence.extend(rao.evidence)
    strength = sum(ratios) / len(ratios) if ratios else None
    score = (
        0.35
        if scores and sum(scores) / len(scores) >= _SAV_SUPPORT_THRESHOLD
        and strength is not None and strength >= 1.0
        else 0.1
    )
    verdict = (
        "；".join(clauses)
        + (
            f"；已验证宫主平均力量比为 {strength:.2f}；"
            if strength is not None else ";"
        )
        + f"{_sav_retention_judgment(scores)}；"
        + f"第12宫主把耗散管理连接到{_HOUSE_THEMES[twelfth_lord_house]}；"
        + ("D1 财富承诺成立" if rao.d1.promise else "D1 财富承诺门未通过，D2 不参与立案")
        + f"；{signal_text(rao.signal)}"
    )
    return DimensionResult(
        "wealth", System.VEDIC, verdict, score, Confidence.HIGH, evidence,
        rule_trace=rao,
    )


def _refs_for_gods(shi_shen: dict[str, str], gods: frozenset[str]) -> list[str]:
    """按透干、月令藏干、他支藏干取财富信号，排除日主自身。"""
    ordered = [
        *(ids.bz_stem(pillar) for pillar in ("year", "month", "hour")),
        *(ids.bz_hidden("month", layer) for layer in ("benqi", "zhongqi", "yuqi")),
        *(
            ids.bz_hidden(pillar, layer)
            for pillar in ("year", "day", "hour")
            for layer in ("benqi", "zhongqi", "yuqi")
        ),
    ]
    return [ref for ref in ordered if shi_shen.get(ref) in gods]


def _wealth_sav_scores(bundle: ChartBundle) -> list[int]:
    """取得第二宫与第十一宫所在星座的 Sarvashtakavarga 分数。"""
    chart = bundle.vedic
    sav = chart.ashtakavarga.get("sarvashtakavarga", {})
    scores: list[int] = []
    for number in (2, 11):
        rasi = str(chart.houses[number]["rasi"])
        value = sav.get(rasi)
        if isinstance(value, int):
            scores.append(value)
    return scores


def _sav_retention_judgment(scores: list[int]) -> str:
    """将第二与第十一宫 SAV 比较转为留存层的条件判断。"""
    if len(scores) != 2:
        return "SAV 资料不完整，不比较所得与积蓄的相对承接"
    second, eleventh = scores
    if eleventh - second >= 3:
        return "第十一宫 SAV 明显高于第二宫，所得机会不等于积蓄同步增长"
    if second - eleventh >= 3:
        return "第二宫 SAV 明显高于第十一宫，积蓄条件相对不弱，但仍需现金流验证"
    return "第二与第十一宫 SAV 接近，所得和积蓄的差异主要由现实分配决定"


def wealth_deep_insight(bundle: ChartBundle, as_of: date) -> DeepInsight | None:
    """以当前大运为背景，输出来源、承接、留存与损失边界四层。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    moment = datetime.combine(as_of, datetime.min.time())
    dayun = next(
        (item for item in chart.da_yun if item.start_date <= moment < item.end_date),
        None,
    )
    if dayun is None:
        return None

    finance_refs = _refs_for_gods(chart.shi_shen, _FINANCE_GODS)
    output_refs = _refs_for_gods(chart.shi_shen, _OUTPUT_GODS)
    peer_refs = _refs_for_gods(chart.shi_shen, _PEER_GODS)
    bazi_refs = [*finance_refs[:2], *output_refs[:1], *peer_refs[:1]] or [ids.bz_stem("day")]
    source_clause = (
        "食伤与财星同时参与，来源更宜从技能、产品、表达或解决问题的能力转化"
        if finance_refs and output_refs else
        "本命财星与食伤链条不完整，来源需靠阶段能力与现实需求连接"
    )
    distribution_clause = (
        "比劫另要求分配边界前置"
        if peer_refs else
        "未见额外比劫位置放大分配主题"
    )
    evidence = [Evidence(
        system=System.BAZI,
        claim=(
            f"当前大运为{dayun.stem_ten_god}，阶段资源背景聚焦"
            f"{_CYCLE_THEMES[dayun.stem_ten_god]}；{source_clause}；{distribution_clause}"
        ),
        refs=[dayun.id, *bazi_refs[:3]],
        polarity=Polarity.NEUTRAL,
        weight=1.0,
        source="子平法·大运与财食伤比劫结构",
    )]

    carrier_clause = "出生时间精度不足，不使用宫位判断承接与耗散"
    retention_clause = "留存只能由现实现金流验证"
    if "houses" in bundle.vedic.available_scope:
        vedic = bundle.vedic
        second_lord = str(vedic.houses[2]["lord"])
        eleventh_lord = str(vedic.houses[11]["lord"])
        twelfth_lord = str(vedic.houses[12]["lord"])
        second_house = int(vedic.grahas[second_lord]["house"])
        eleventh_house = int(vedic.grahas[eleventh_lord]["house"])
        twelfth_house = int(vedic.grahas[twelfth_lord]["house"])
        scores = _wealth_sav_scores(bundle)
        carrier_clause = (
            f"积蓄宫主把资源连到{_HOUSE_THEMES[second_house]}，"
            f"所得宫主把机会连到{_HOUSE_THEMES[eleventh_house]}"
        )
        retention_clause = _sav_retention_judgment(scores)
        evidence.extend([
            Evidence(
                system=System.VEDIC,
                claim=carrier_clause,
                refs=[
                    ids.vd_house(2), ids.vd_graha(second_lord),
                    ids.vd_house(11), ids.vd_graha(eleventh_lord),
                ],
                polarity=Polarity.NEUTRAL,
                weight=1.0,
                source="BPHS·第二十一宫主落宫",
            ),
            Evidence(
                system=System.VEDIC,
                claim=(
                    f"{retention_clause}；第十二宫主把耗散管理连到"
                    f"{_HOUSE_THEMES[twelfth_house]}"
                ),
                refs=[
                    ids.vd_house(2), ids.vd_house(11),
                    ids.vd_house(12), ids.vd_graha(twelfth_lord),
                ],
                polarity=Polarity.NEUTRAL,
                weight=0.9,
                source="Ashtakavarga·SAV 与 BPHS·第十二宫主",
            ),
        ])

    boundary = (
        "合作前把分配、决策权、追加投入与退出日期写清，并先定义单项可承受损失"
        if peer_refs else
        "投入前同时定义金额上限、时间上限和退出条件，不用收入增长代替净资产校验"
    )
    return DeepInsight(
        dimension="resource_pattern",
        title="财富承接：来源、承接、留存与损失边界",
        statement=(
            f"来源：当前{dayun.stem_ten_god}大运下，{source_clause}。"
            f"承接：{carrier_clause}。留存：{retention_clause}。"
            f"损失边界：{boundary}。这是资源结构假设，不是收入或投资收益预测。"
        ),
        kind=InsightKind.HYPOTHESIS,
        confidence=Confidence.HIGH if len(evidence) >= 3 else Confidence.MEDIUM,
        verification_questions=[
            "过去三年新增资源主要来自专业交付、平台、客户、合作还是资产价格？",
            "收入增加时，净资产、现金流安全垫和可自由支配时间是否同步改善？",
            "最大的资源漏口更接近合作分配、固定成本、追加投入，还是无法按时退出？",
        ],
        advice=[
            "把收入来源、净留存、资金占用时间和最大回撤分成四列，至少连续记录三个月。",
            boundary,
            "优先选择能同时积累现金流、技能、客户或长期信用中至少两项的机会。",
        ],
        evidence=evidence,
    )
