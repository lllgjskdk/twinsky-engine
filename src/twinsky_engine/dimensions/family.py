"""家庭、居住基础、照料与代际支持的双盘规则。"""

from __future__ import annotations

import re

from twinsky_engine import constants, ids
from twinsky_engine.bazi import populate_shi_shen
from twinsky_engine.rao import FAMILY_TOPIC, assess_topic, signal_text
from twinsky_engine.schema import (
    ChartBundle,
    Confidence,
    CrossStatus,
    CrossValidation,
    DimensionResult,
    Evidence,
    Polarity,
    System,
)

_SUPPORT_GODS = frozenset({"正印", "偏印"})
_RESOURCE_GODS = frozenset({"正财", "偏财"})
_HOUSE_THEMES = {
    1: "个人身份", 2: "家庭资源与表达", 3: "沟通、手足与行动",
    4: "居住、安全感与内部稳定", 5: "教育、创造与长期投入", 6: "照料分工与问题处理",
    7: "伴侣、协商与共同决策", 8: "共同资源与深层责任", 9: "价值观、教育与跨地域经验",
    10: "职业责任与公共角色", 11: "圈层、长期目标与所得", 12: "距离、幕后付出与恢复",
}
_EARLY_FAMILY_TONE = {
    "比肩": "家里更强调自己负责、平等协作，也容易各有主见",
    "劫财": "成长过程中竞争、比较、资源分配和边界感较突出",
    "正印": "照料与教育支持较稳定，家人倾向替你安排或兜底",
    "偏印": "照料方式不太常规，支持、要求与距离感可能同时存在",
    "正财": "家庭重视现实秩序、稳定投入和责任兑现",
    "偏财": "家庭对外事务与资源调度较灵活，但分配边界需要说清",
    "正官": "家中规则、体面和可被认可的路径较受重视",
    "七杀": "家中要求和压力来得直接，容易形成先扛住再表达的习惯",
    "食神": "家庭更愿意通过照顾生活、提供体验和宽松沟通表达支持",
    "伤官": "家庭成员表达直接，既鼓励能力，也容易因评价和意见发生摩擦",
}

_CARE_ROLE_BY_HOUSE = {
    1: "主要照料者容易把注意力集中在你的个人状态与选择上",
    2: "主要照料者更常通过金钱、饮食、物质安排或语言表达关心",
    3: "主要照料者重视沟通、行动和学习安排，也可能频繁介入细节",
    4: "主要照料者与居住、安全感和家庭内部稳定联系最紧",
    5: "主要照料者更在意教育、成绩、兴趣培养和长期投入",
    6: "主要照料者的关心常表现为处理日常问题、催促安排或替家里收尾",
    7: "主要照料者会明显介入伴侣、合作和重要关系选择",
    8: "主要照料者与共同资源、隐性压力或长期责任绑定较深",
    9: "主要照料者重视教育、价值观、远行或更大的发展路径",
    10: "主要照料者更在意职业表现、社会责任和对外评价",
    11: "主要照料者更常通过人脉、机会、长期目标或资源接入提供支持",
    12: "主要照料者的付出较幕后，关系中也容易出现距离、牺牲或恢复需求",
}

_AUTHORITY_ROLE_BY_HOUSE = {
    1: "父系或家庭权威对你的自我定位和重大选择影响直接",
    2: "父系或家庭权威更看重资源、表达方式和家庭秩序",
    3: "父系或家庭权威更看重行动力、沟通方式和个人能力",
    4: "父系或家庭权威与住所、家庭稳定和内部决定联系紧密",
    5: "父系或家庭权威更重视教育成果、能力证明和长期投入",
    6: "父系或家庭权威更像规则、任务和现实责任的来源",
    7: "父系或家庭权威容易通过协商、伴侣选择或对外关系介入重大决定",
    8: "父系或家庭权威与共同资源、控制感或深层责任联系较强",
    9: "父系或家庭权威重视原则、教育、传统和人生方向",
    10: "父系或家庭权威更看重事业路径、名声和社会角色",
    11: "父系或家庭权威更关注长期目标、圈层和现实所得",
    12: "父系或家庭权威的影响较间接，可能伴随距离、缺席感或幕后付出",
}


def analyze_family(bundle: ChartBundle) -> CrossValidation:
    """整合原生环境、家庭决策方式与现实支持边界。"""
    bazi = _bazi_family(bundle)
    vedic = _vedic_family(bundle)
    return _reconcile_family(bazi, vedic)


def _bazi_family(bundle: ChartBundle) -> DimensionResult:
    """以年柱立早年环境，以印／财和年日关系观察支持与分工。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    year_stem_ref = ids.bz_stem("year")
    month_stem_ref = ids.bz_stem("month")
    year_god = chart.shi_shen[year_stem_ref]
    month_god = chart.shi_shen[month_stem_ref]
    evidence = [Evidence(
        System.BAZI,
        f"年干{year_god}作为早年环境信号，月干{month_god}补充成长规则与现实分工方式",
        [ids.bz_pillar("year"), year_stem_ref, month_stem_ref],
        Polarity.NEUTRAL, 1.0, "子平法·年柱与月柱家庭环境",
    )]
    role_refs = _refs_by_ten_gods(
        chart.shi_shen,
        _SUPPORT_GODS | _RESOURCE_GODS,
    )
    if role_refs:
        present = list(dict.fromkeys(chart.shi_shen[item] for item in role_refs))
        evidence.append(Evidence(
            System.BAZI,
            f"印财系统见{'、'.join(present)}，家庭主题同时涉及照料教育与现实资源分配",
            role_refs[:4], Polarity.NEUTRAL, 0.9,
            "子平法·印星支持与财星现实责任",
        ))
    origin_relation = constants.branch_relation(
        chart.branches["year"],
        chart.branches["day"],
    )
    if origin_relation is not None:
        evidence.append(Evidence(
            System.BAZI,
            f"年支与日支形成{origin_relation}，当前选择与原生家庭节奏需要持续协调",
            [ids.bz_branch("year"), ids.bz_branch("day")],
            Polarity.POSITIVE if origin_relation == "六合" else Polarity.NEGATIVE,
            0.9, "渊海子平·年日支合冲害",
        ))
    pressure = origin_relation in {"六冲", "六害"}
    verdict = (
        f"家庭支持包含照料、规则与资源分工；年日{origin_relation}使个人选择与原生环境之间的协调成本较显性"
        if pressure else
        "家庭支持更适合拆成照料、教育、现实资源和责任分工四项逐一核验"
    )
    return DimensionResult(
        "family", System.BAZI, verdict,
        -0.1 if pressure else 0.05, Confidence.MEDIUM, evidence,
    )


def _vedic_family(bundle: ChartBundle) -> DimensionResult:
    """以 D1 第四宫立家庭基础，以第九宫补充代际价值与传承。"""
    chart = bundle.vedic
    if "houses" not in chart.available_scope:
        return DimensionResult(
            "family", System.VEDIC,
            "出生时间精度不足，第四／第九宫与 D12 判断已关闭",
            0.0, Confidence.LOW, [Evidence(
                System.VEDIC,
                "仅保留月亮位置，不能据此判断家庭宫位或父母分盘",
                [ids.vd_graha("moon")], Polarity.NEUTRAL, 0.5,
                "PROJECT.md·时间精度降级",
            )],
        )
    rao = assess_topic(chart, FAMILY_TOPIC)
    fourth_lord = str(chart.houses[4]["lord"])
    fourth_lord_house = int(chart.grahas[fourth_lord]["house"])
    ninth_lord = str(chart.houses[9]["lord"])
    ninth_lord_house = int(chart.grahas[ninth_lord]["house"])
    evidence = [Evidence(
        System.VEDIC,
        f"D1 第四宫主落第{fourth_lord_house}宫，家庭与居住基础连接{_HOUSE_THEMES[fourth_lord_house]}",
        [ids.vd_house(4), ids.vd_graha(fourth_lord), ids.vd_house(fourth_lord_house)],
        Polarity.NEUTRAL, 1.0, "BPHS·D1 第四宫主落宫",
    )]
    occupants = [
        name for name, graha in chart.grahas.items()
        if int(graha["house"]) == 4
    ]
    if occupants:
        evidence.append(Evidence(
            System.VEDIC,
            "D1 第四宫有行星直接参与，居住、安全感与家庭内部稳定是显性议题",
            [ids.vd_house(4), *(ids.vd_graha(item) for item in occupants[:3])],
            Polarity.NEUTRAL, 0.9, "BPHS·D1 第四宫行星",
        ))
    matrikaraka = chart.karakas.get("Matrikaraka")
    if matrikaraka is not None:
        evidence.append(Evidence(
            System.VEDIC,
            "Matrikaraka 辅助观察照料、成长支持与家庭内部角色",
            [str(matrikaraka["id"]), ids.vd_graha("moon")],
            Polarity.NEUTRAL, 0.8, "Jaimini·Matrikaraka",
        ))
    evidence.append(Evidence(
        System.VEDIC,
        f"D1 第九宫主落第{ninth_lord_house}宫，代际价值、教育与传承连接{_HOUSE_THEMES[ninth_lord_house]}",
        [ids.vd_house(9), ids.vd_graha(ninth_lord), ids.vd_house(ninth_lord_house), ids.vd_graha("sun")],
        Polarity.NEUTRAL, 0.8, "BPHS·D1 第九宫与太阳",
    ))
    evidence.extend(rao.d1.evidence)
    evidence.extend(rao.d1.afflictions)
    evidence.extend(rao.evidence)
    return DimensionResult(
        "family", System.VEDIC,
        (
            f"D1 把家庭基础连接到{_HOUSE_THEMES[fourth_lord_house]}，"
            f"把代际价值与传承连接到{_HOUSE_THEMES[ninth_lord_house]}；"
            + ("D1 家庭承诺成立" if rao.d1.promise else "D1 家庭承诺门未通过，D12 不参与立案")
            + f"；D9／D12：{signal_text(rao.signal)}"
        ),
        0.0, Confidence.MEDIUM, evidence, rule_trace=rao,
    )


def _reconcile_family(
    bazi: DimensionResult,
    vedic: DimensionResult,
) -> CrossValidation:
    """把原生环境与现实承接整合为一条可核验家庭主判断。"""
    bazi_pressure = any(
        "六冲" in item.claim or "六害" in item.claim
        for item in bazi.evidence
    )
    structure_evidence = _family_structure_evidence(vedic)
    structure_clause = (
        "两层证据同时提示家庭角色稳定性需要重点核验：现实中优先区分长期距离、主要照料责任集中，"
        "或某一权威角色参与较少；这不等于法律离异或亲属疾病。"
        if structure_evidence is not None else ""
    )
    year_god, month_god = _family_ten_gods(bazi)
    fourth_house, ninth_house = _family_role_houses(vedic)
    early_tone = _EARLY_FAMILY_TONE.get(year_god, "原生家庭有自己稳定的处事规则")
    growth_tone = _EARLY_FAMILY_TONE.get(month_god, "成长阶段更强调现实分工")
    role_parts = [
        _CARE_ROLE_BY_HOUSE.get(fourth_house, "主要照料者承担日常支持与家庭稳定"),
        _AUTHORITY_ROLE_BY_HOUSE.get(ninth_house, "父系或家庭权威承担规则与重大决定"),
    ]
    boundary = (
        "你成年后的自主选择与原生家庭节奏并不总是一致，居住、关系或资源决定更容易成为摩擦点。"
        if bazi_pressure else
        "家庭未必缺少支持，但支持常和意见、安排或责任绑在一起；你更需要保留自己的决定权。"
    )
    resolution = (
        f"家庭氛围更像这样：{early_tone}；{growth_tone}。"
        f"角色分工上，{role_parts[0]}；{role_parts[1]}。{boundary}"
    )
    if structure_clause:
        resolution = f"{resolution}{structure_clause}"
    return CrossValidation(
        "family",
        CrossStatus.RECONCILED if bazi_pressure else CrossStatus.COMPLEMENT,
        "八字说明原生环境与分工方式，D1 说明家庭基础及代际价值落在哪些生活场域。",
        bazi,
        vedic,
        resolution,
        [
            "不得据此推断家庭财富、父母职业、疾病、死亡或具体亲属事件",
            "D12 只能细化 D1 已有家庭与传承承诺，不得推断父母隐私",
        ],
        [
            Evidence(
                System.BAZI, bazi.verdict,
                _decisive_refs(bazi.evidence, ("年支与日支", "印财系统", "年干")),
                Polarity.NEUTRAL, 0.9, "合参规则·家庭来源与分工",
            ),
            Evidence(
                System.VEDIC, vedic.verdict,
                _decisive_refs(vedic.evidence, ("D1 第四宫主", "D1 第九宫主")),
                Polarity.NEUTRAL, 1.0, "合参规则·D1 家庭基础与传承",
            ),
            *([structure_evidence] if structure_evidence is not None else []),
        ],
    )


def _family_structure_evidence(vedic: DimensionResult) -> Evidence | None:
    """D1 与 D12 同时受损时，仅建立家庭角色稳定性核验候选。"""
    trace = vedic.rule_trace
    if trace is None:
        return None
    d1_negative = trace.d1.afflictions
    d12_negative = [
        item for item in trace.evidence
        if item.polarity is Polarity.NEGATIVE and item.claim.startswith("D12")
    ]
    if not d1_negative or not d12_negative:
        return None
    decisive = sorted(
        [*d1_negative, *d12_negative],
        key=lambda item: item.weight,
        reverse=True,
    )[:2]
    refs = list(dict.fromkeys(ref for item in decisive for ref in item.refs))[:4]
    return Evidence(
        System.VEDIC,
        "D1 家庭轴受损且 D12 同向验证，家庭角色稳定性列为优先核验候选",
        refs,
        Polarity.NEGATIVE,
        0.8,
        "K.N. Rao·D1 承诺前置与 D12 父母角色验证",
    )


def _family_ten_gods(result: DimensionResult) -> tuple[str, str]:
    """从已冻结的年／月干证据取家庭基调，不重新读取命盘。"""
    match = next(
        (item for item in result.evidence if item.claim.startswith("年干")),
        None,
    )
    if match is None:
        return "", ""
    parsed = re.match(r"年干(.+?)作为.*?月干(.+?)补充", match.claim)
    return parsed.groups() if parsed is not None else ("", "")


def _family_role_houses(result: DimensionResult) -> tuple[int, int]:
    """从第四／第九宫主证据取角色落点，避免在合参层重复计算。"""
    houses: list[int] = []
    for marker in ("D1 第四宫主落第", "D1 第九宫主落第"):
        item = next((e for e in result.evidence if e.claim.startswith(marker)), None)
        parsed = re.search(r"落第(\d+)宫", item.claim) if item else None
        houses.append(int(parsed.group(1)) if parsed else 0)
    return houses[0], houses[1]


def _refs_by_ten_gods(shi_shen: dict[str, str], gods: frozenset[str]) -> list[str]:
    """按透干、月令藏干、其他藏干排序家庭支持／资源信号。"""
    ordered = [
        *(ids.bz_stem(pillar) for pillar in ("year", "month", "hour")),
        *(ids.bz_hidden("month", layer) for layer in ("benqi", "zhongqi", "yuqi")),
        *(ids.bz_hidden(pillar, layer) for pillar in ("year", "day", "hour") for layer in ("benqi", "zhongqi", "yuqi")),
    ]
    return [item for item in ordered if shi_shen.get(item) in gods]


def _decisive_refs(evidence: list[Evidence], markers: tuple[str, ...]) -> list[str]:
    """只保留真正参与合参裁决的一条证据位置。"""
    for marker in markers:
        item = next((candidate for candidate in evidence if marker in candidate.claim), None)
        if item is not None:
            return item.refs[:4]
    return evidence[0].refs[:4]
