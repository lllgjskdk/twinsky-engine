"""K.N. Rao 式 D1 前置、分盘验证与大运耦合规则。"""

from __future__ import annotations

from datetime import datetime

from . import ids
from .constants import VARGOTTAMA_MULTIPLIER
from .schema import (
    Confidence,
    D1Verdict,
    Evidence,
    ForecastWindow,
    Polarity,
    RaoAssessment,
    RaoSignal,
    RaoTopicSpec,
    System,
    VedicChart,
)

_SIGNAL_TEXT = {
    RaoSignal.CONFIRM: "主题分盘支持 D1 已有承诺",
    RaoSignal.DAMAGE: "主题分盘提示承接条件受损",
    RaoSignal.QUALIFY: "主题分盘同时存在支持与限制",
    RaoSignal.TIMING: "时间层已形成主题触发",
    RaoSignal.NULL: "主题分盘没有提供决定性增量",
}


def signal_text(signal: RaoSignal) -> str:
    """把内部 Rao 枚举翻译为用户可读的规则结论。"""
    return _SIGNAL_TEXT[signal]

CAREER_TOPIC = RaoTopicSpec(
    key="career",
    houses=(10,),
    varga="d10",
    natural_karakas=("sun", "saturn"),
)
WEALTH_TOPIC = RaoTopicSpec(
    key="wealth",
    houses=(2, 11),
    varga="d2",
    natural_karakas=("jupiter", "venus"),
)
CHILDREN_TOPIC = RaoTopicSpec(
    key="children",
    houses=(5,),
    varga="d7",
    natural_karakas=("jupiter",),
)
FAMILY_TOPIC = RaoTopicSpec(
    key="family",
    houses=(4, 9),
    varga="d12",
    natural_karakas=("moon", "sun"),
)
PROPERTY_TOPIC = RaoTopicSpec(
    key="property",
    houses=(4,),
    varga="d4",
    natural_karakas=("mars",),
)
EDUCATION_TOPIC = RaoTopicSpec(
    key="education",
    houses=(4, 5),
    varga="d24",
    natural_karakas=("mercury", "jupiter"),
)
SIBLINGS_TOPIC = RaoTopicSpec(
    key="siblings",
    houses=(3,),
    varga="d3",
    natural_karakas=("mars",),
)
MOBILITY_TOPIC = RaoTopicSpec(
    key="mobility",
    houses=(4,),
    varga="d16",
    natural_karakas=("venus",),
)
RELOCATION_TOPIC = RaoTopicSpec(
    key="relocation",
    houses=(4, 9, 12),
    varga="d4",
    natural_karakas=("moon", "rahu"),
)
_TOPICS = {
    item.key: item
    for item in (
        CAREER_TOPIC,
        WEALTH_TOPIC,
        CHILDREN_TOPIC,
        FAMILY_TOPIC,
        PROPERTY_TOPIC,
        EDUCATION_TOPIC,
        SIBLINGS_TOPIC,
        MOBILITY_TOPIC,
        RELOCATION_TOPIC,
    )
}
_TOPIC_LABELS = {
    "career": "事业",
    "wealth": "财富",
    "relationship": "关系",
    "children": "子女与传承",
    "family": "家庭与代际",
    "property": "住所与固定资产",
    "education": "教育与学习",
    "siblings": "手足与同辈",
    "mobility": "交通与移动",
    "relocation": "迁居与远距流动",
}


def relationship_topic(gender: str) -> RaoTopicSpec:
    """按项目既定性别口径取得关系自然指示星。"""
    karakas = ("venus",) if gender.lower() == "male" else ("jupiter", "venus")
    return RaoTopicSpec("relationship", (7,), "d9", karakas)


def topic_for(dimension: str, gender: str) -> RaoTopicSpec | None:
    """从单一注册源取得维度的 Rao 主题映射。"""
    if dimension == "relationship":
        return relationship_topic(gender)
    return _TOPICS.get(dimension)

_DUSTHANAS = {6, 8, 12}
_KENDRA_TRIKONA = {1, 4, 5, 7, 9, 10}
_STRONG_DIGNITIES = {"exalted", "mooltrikona", "own_sign"}
_WEAK_DIGNITIES = {"debilitated"}


def assess_topic(chart: VedicChart, topic: RaoTopicSpec) -> RaoAssessment:
    """先判 D1 承诺，再以 D9 与主题分盘验证；分盘不得越过 D1。"""
    d1 = judge_d1(chart, topic)
    if not d1.promise:
        return RaoAssessment(
            topic=topic,
            d1=d1,
            signal=RaoSignal.DAMAGE if d1.afflictions else RaoSignal.NULL,
        )

    evidence = [
        *(_confirmation_layer(chart, topic, "d9") if topic.varga != "d9" else []),
        *_varga_lagna_layer(chart, topic),
        *_same_house_layer(chart, topic),
        *_migration_layer(chart, topic),
    ]
    positive = any(item.polarity is Polarity.POSITIVE for item in evidence)
    negative = any(item.polarity is Polarity.NEGATIVE for item in evidence)
    signal = (
        RaoSignal.QUALIFY if positive and negative else
        RaoSignal.CONFIRM if positive else
        RaoSignal.DAMAGE if negative else
        RaoSignal.NULL
    )
    return RaoAssessment(topic=topic, d1=d1, signal=signal, evidence=_dedupe(evidence))


def judge_d1(chart: VedicChart, topic: RaoTopicSpec) -> D1Verdict:
    """用宫、宫主、指示星及 PACDARES 关系判定 D1 是否允许主题成立。"""
    if "houses" not in chart.available_scope:
        evidence = Evidence(
            system=System.VEDIC,
            claim="出生时间精度不足，D1 宫位承诺门已关闭",
            refs=[ids.vd_graha(topic.natural_karakas[0])],
            polarity=Polarity.NEUTRAL,
            weight=0.5,
            source="PROJECT.md·时间精度降级",
        )
        return D1Verdict(topic.key, False, 0.0, [evidence])

    evidence: list[Evidence] = []
    afflictions: list[Evidence] = []
    lord_polarities: list[Polarity] = []
    for number in topic.houses:
        house = chart.houses[number]
        lord = str(house["lord"])
        lord_data = chart.grahas[lord]
        lord_polarity = _placement_polarity(lord_data)
        lord_polarities.append(lord_polarity)
        lord_evidence = Evidence(
            system=System.VEDIC,
            claim=(
                f"D1 第{number}宫主落第{lord_data['house']}宫，"
                f"尊贵度为{lord_data['dignity']}"
            ),
            refs=[ids.vd_house(number), ids.vd_graha(lord), ids.vd_house(int(lord_data["house"]))],
            polarity=lord_polarity,
            weight=1.0,
            source="K.N. Rao·PAC位置·D1宫与宫主",
        )
        (afflictions if lord_polarity is Polarity.NEGATIVE else evidence).append(lord_evidence)

        for graha in _house_occupants(chart, number):
            data = chart.grahas[graha]
            item = Evidence(
                system=System.VEDIC,
                claim=f"D1 第{number}宫内有{graha}，尊贵度为{data['dignity']}",
                refs=[ids.vd_house(number), ids.vd_graha(graha)],
                polarity=_dignity_polarity(str(data["dignity"])),
                weight=0.8,
                source="K.N. Rao·PAC位置·D1主题宫",
            )
            (afflictions if item.polarity is Polarity.NEGATIVE else evidence).append(item)

        target_rasi = str(house["rasi"])
        for graha, data in chart.grahas.items():
            if target_rasi not in data.get("aspects", ()):
                continue
            item = Evidence(
                system=System.VEDIC,
                claim=f"D1 {graha} 对第{number}宫形成相位参与",
                refs=[ids.vd_graha(graha), ids.vd_house(number)],
                polarity=_dignity_polarity(str(data["dignity"])),
                weight=0.65,
                source="K.N. Rao·PAC相位",
            )
            (afflictions if item.polarity is Polarity.NEGATIVE else evidence).append(item)

        for graha, data in chart.grahas.items():
            if graha == lord or data["rasi"] != lord_data["rasi"]:
                continue
            item = Evidence(
                system=System.VEDIC,
                claim=f"D1 {graha}与第{number}宫主同座，参与主题承诺",
                refs=[ids.vd_graha(lord), ids.vd_graha(graha), ids.vd_rasi(str(data["rasi"]))],
                polarity=_dignity_polarity(str(data["dignity"])),
                weight=0.65,
                source="K.N. Rao·PAC合相",
            )
            (afflictions if item.polarity is Polarity.NEGATIVE else evidence).append(item)

        evidence.extend(_exchange_evidence(chart, number, lord))
        evidence.extend(_pacdares_yoga_evidence(chart, topic, number, lord))
    for karaka in topic.natural_karakas:
        data = chart.grahas[karaka]
        item = Evidence(
            system=System.VEDIC,
            claim=f"D1 自然指示星{karaka}落第{data['house']}宫，尊贵度为{data['dignity']}",
            refs=[ids.vd_graha(karaka), ids.vd_house(int(data["house"]))],
            polarity=_placement_polarity(data),
            weight=0.7,
            source="K.N. Rao·PAC位置·D1自然指示星",
        )
        (afflictions if item.polarity is Polarity.NEGATIVE else evidence).append(item)

    if topic.key == "wealth":
        evidence.extend(_wealth_retention_evidence(chart))

    positive_weight = sum(item.weight for item in evidence if item.polarity is Polarity.POSITIVE)
    negative_weight = sum(item.weight for item in afflictions)
    total = positive_weight + negative_weight
    strength = positive_weight / total if total else 0.5
    decisive_support = positive_weight > 0.0
    all_lords_damaged = all(item is Polarity.NEGATIVE for item in lord_polarities)
    promise = not all_lords_damaged or decisive_support
    return D1Verdict(
        topic.key,
        promise,
        strength,
        _dedupe(evidence),
        _dedupe(afflictions),
    )


def dasha_windows(
    chart: VedicChart,
    assessment: RaoAssessment,
    start: datetime,
    end: datetime,
) -> list[ForecastWindow]:
    """仅为 D1 与主题分盘双侧相关的 MD/AD 生成 TIMING 窗口。"""
    if start >= end:
        raise ValueError("大运窗口起始时间必须早于结束时间")
    if not assessment.d1.promise:
        return []

    topic = assessment.topic
    d1_roles = _d1_role_map(chart, topic)
    varga_roles = _varga_role_map(chart, topic)
    result: list[ForecastWindow] = []
    for maha in chart.dashas:
        result.extend(_period_window(maha, d1_roles, varga_roles, topic, start, end, 0.8))
        for antar in maha.get("subperiods", ()):
            result.extend(_period_window(antar, d1_roles, varga_roles, topic, start, end, 0.9))
    return result


def dasha_lord_relevance(
    chart: VedicChart,
    topic: RaoTopicSpec,
    lord: str,
) -> tuple[bool, bool]:
    """返回大运主星在 D1 与主题分盘是否分别承担主题职责。"""
    return lord in _d1_role_map(chart, topic), lord in _varga_role_map(chart, topic)


def _period_window(
    period: dict[str, object],
    d1_roles: dict[str, list[str]],
    varga_roles: dict[str, list[str]],
    topic: RaoTopicSpec,
    start: datetime,
    end: datetime,
    weight: float,
) -> list[ForecastWindow]:
    """将一段双侧相关大运裁成查询范围内的时间证据。"""
    lord = str(period["lord"])
    period_start = period["start"]
    period_end = period["end"]
    assert isinstance(period_start, datetime) and isinstance(period_end, datetime)
    if lord not in d1_roles or lord not in varga_roles:
        return []
    overlap_start = max(start, period_start)
    overlap_end = min(end, period_end)
    if overlap_start >= overlap_end:
        return []
    level = str(period["level"])
    d1_detail = "／".join(d1_roles[lord])
    varga_detail = "／".join(varga_roles[lord])
    evidence = Evidence(
        system=System.VEDIC,
        claim=(
            f"{level} 主星{lord}在 D1 以{d1_detail}参与，"
            f"并在 {topic.varga.upper()} 以{varga_detail}再次连接"
            f"{_TOPIC_LABELS[topic.key]}主题"
        ),
        refs=[str(period["id"]), ids.vd_graha(lord), ids.vd_graha(lord, topic.varga)],
        polarity=Polarity.NEUTRAL,
        weight=weight,
        source="K.N. Rao·本命承诺—分盘—大运耦合",
    )
    return [ForecastWindow(
        dimension=topic.key,
        start=overlap_start,
        end=overlap_end,
        verdict="大运主星在 D1 与主题分盘双侧相关，只形成兑现窗口，不预设具体事件结果。",
        confidence=Confidence.HIGH,
        evidence=[evidence],
        rule_signal=RaoSignal.TIMING,
    )]


def _confirmation_layer(chart: VedicChart, topic: RaoTopicSpec, division: str) -> list[Evidence]:
    """D9 只检查 D1 角色的长期强度，不建立新的主题角色。"""
    if division not in chart.vargas:
        return []
    evidence: list[Evidence] = []
    for graha, roles in _d1_role_map(chart, topic).items():
        d1_data = chart.grahas[graha]
        data = chart.vargas[division]["grahas"][graha]
        polarity = _varga_polarity(data)
        vargottama = data["rasi"] == d1_data["rasi"]
        if vargottama:
            polarity = Polarity.POSITIVE
        if polarity is Polarity.NEUTRAL:
            continue
        weight = min(1.0, 0.6 * (VARGOTTAMA_MULTIPLIER if vargottama else 1.0))
        detail = "且为 Vargottama" if vargottama else f"尊贵度为{data['dignity']}"
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=f"D9 中 D1 的{'／'.join(roles)}{graha}落第{data['house']}宫，{detail}",
            refs=[ids.vd_graha(graha), ids.vd_graha(graha, division), ids.vd_house(int(data["house"]), division)],
            polarity=polarity,
            weight=weight,
            source="Rao教学法·D9强度复核",
        ))
    return evidence


def _varga_lagna_layer(chart: VedicChart, topic: RaoTopicSpec) -> list[Evidence]:
    """检查主题分盘上升主的落宫与尊贵度。"""
    varga = chart.vargas[topic.varga]
    lord = str(varga["houses"][1]["lord"])
    data = varga["grahas"][lord]
    polarity = _varga_polarity(data)
    if polarity is Polarity.NEUTRAL:
        return []
    return [Evidence(
        system=System.VEDIC,
        claim=f"{topic.varga.upper()} 上升主{lord}落第{data['house']}宫，尊贵度为{data['dignity']}",
        refs=[ids.vd_lagna(topic.varga), ids.vd_graha(lord, topic.varga), ids.vd_house(int(data["house"]), topic.varga)],
        polarity=polarity,
        weight=0.8,
        source="Rao教学法·分盘上升层",
    )]


def _same_house_layer(chart: VedicChart, topic: RaoTopicSpec) -> list[Evidence]:
    """检查主题分盘中的同号宫、宫主及实际落入行星。"""
    varga = chart.vargas[topic.varga]
    evidence: list[Evidence] = []
    for number in topic.houses:
        house = varga["houses"][number]
        lord = str(house["lord"])
        lord_data = varga["grahas"][lord]
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=(f"{topic.varga.upper()} 第{number}宫主{lord}落第"
                   f"{lord_data['house']}宫，尊贵度为{lord_data['dignity']}"),
            refs=[ids.vd_house(number, topic.varga), ids.vd_graha(lord, topic.varga), ids.vd_house(int(lord_data["house"]), topic.varga)],
            polarity=_varga_polarity(lord_data),
            weight=0.75,
            source="Rao教学法·分盘同号宫位层",
        ))
        for graha in _varga_house_occupants(varga, number):
            data = varga["grahas"][graha]
            evidence.append(Evidence(
                system=System.VEDIC,
                claim=f"{topic.varga.upper()} 第{number}宫有{graha}参与",
                refs=[ids.vd_house(number, topic.varga), ids.vd_graha(graha, topic.varga)],
                polarity=_dignity_polarity(str(data["dignity"])),
                weight=0.6,
                source="Rao教学法·分盘同号宫位层",
            ))
    return evidence


def _migration_layer(chart: VedicChart, topic: RaoTopicSpec) -> list[Evidence]:
    """把 D1 宫主、自然指示星与宫内行星投射进主题分盘。"""
    varga = chart.vargas[topic.varga]
    evidence: list[Evidence] = []
    for graha, roles in _d1_role_map(chart, topic).items():
        data = varga["grahas"][graha]
        polarity = _varga_polarity(data)
        vargottama = data["rasi"] == chart.grahas[graha]["rasi"]
        if vargottama:
            polarity = Polarity.POSITIVE
        if polarity is Polarity.NEUTRAL:
            continue
        weight = min(1.0, 0.7 * (VARGOTTAMA_MULTIPLIER if vargottama else 1.0))
        detail = "Vargottama" if vargottama else str(data["dignity"])
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=(f"D1 的{'／'.join(roles)}{graha}迁入 {topic.varga.upper()} 第"
                   f"{data['house']}宫，状态为{detail}"),
            refs=[ids.vd_graha(graha), ids.vd_graha(graha, topic.varga), ids.vd_house(int(data["house"]), topic.varga)],
            polarity=polarity,
            weight=weight,
            source="Rao教学法·D1角色迁移层",
        ))
    return evidence


def _exchange_evidence(chart: VedicChart, house: int, lord: str) -> list[Evidence]:
    """识别主题宫主与其所落星座宫主的直接互换。"""
    dispositor = _rasi_lord(str(chart.grahas[lord]["rasi"]))
    if dispositor == lord or chart.grahas[dispositor]["rasi"] != chart.houses[house]["rasi"]:
        return []
    return [Evidence(
        system=System.VEDIC,
        claim=f"D1 第{house}宫主{lord}与{dispositor}形成直接互换",
        refs=[ids.vd_graha(lord), ids.vd_graha(dispositor)],
        polarity=Polarity.POSITIVE,
        weight=0.8,
        source="K.N. Rao·PACDARES-E宫主互换",
    )]


def _pacdares_yoga_evidence(
    chart: VedicChart,
    topic: RaoTopicSpec,
    house: int,
    lord: str,
) -> list[Evidence]:
    """只登记已明确冻结的事业 Rajayoga 与财富 Dhana 关联。"""
    if topic.key == "career" and house == 10:
        targets = (1, 5, 9)
        yoga = "R事业Rajayoga"
        claim = "D1 第10宫主与第{number}宫主发生明确关联"
    elif topic.key == "wealth" and house in {2, 11}:
        targets = (1, 5, 9)
        yoga = "D财富Dhana yoga"
        claim = f"D1 第{house}宫主与第{{number}}宫主发生明确关联"
    else:
        return []
    result: list[Evidence] = []
    lord_data = chart.grahas[lord]
    for number in targets:
        other = str(chart.houses[number]["lord"])
        other_data = chart.grahas[other]
        if _grahas_connected(lord, lord_data, other, other_data):
            result.append(Evidence(
                system=System.VEDIC,
                claim=claim.format(number=number),
                refs=[ids.vd_house(house), ids.vd_graha(lord), ids.vd_house(number), ids.vd_graha(other)],
                polarity=Polarity.POSITIVE,
                weight=0.8,
                source=f"K.N. Rao体系·PACDARES-{yoga}",
            ))
    return result


def _wealth_retention_evidence(chart: VedicChart) -> list[Evidence]:
    """第二、十一宫主有明确关联时，记录所得转成积累的承接条件。"""
    second_lord = str(chart.houses[2]["lord"])
    eleventh_lord = str(chart.houses[11]["lord"])
    if not _grahas_connected(
        second_lord,
        chart.grahas[second_lord],
        eleventh_lord,
        chart.grahas[eleventh_lord],
    ):
        return []
    return [Evidence(
        system=System.VEDIC,
        claim="D1 第二宫主与第十一宫主有明确关联，所得与积累通道相连",
        refs=[
            ids.vd_house(2),
            ids.vd_graha(second_lord),
            ids.vd_house(11),
            ids.vd_graha(eleventh_lord),
        ],
        polarity=Polarity.POSITIVE,
        weight=0.8,
        source="K.N. Rao体系·PACDARES-D所得与积累",
    )]


def _grahas_connected(
    first: str,
    first_data: dict[str, object],
    second: str,
    second_data: dict[str, object],
) -> bool:
    """以同星、同座或任一方 Parashari 相位识别两颗宫主的关联。"""
    return (
        first == second
        or first_data["rasi"] == second_data["rasi"]
        or second_data["rasi"] in first_data.get("aspects", ())
        or first_data["rasi"] in second_data.get("aspects", ())
    )


def _d1_role_map(chart: VedicChart, topic: RaoTopicSpec) -> dict[str, list[str]]:
    """合并同一行星承担的多个 D1 角色，防止迁移层重复计权。"""
    result: dict[str, list[str]] = {}
    for number in topic.houses:
        result.setdefault(str(chart.houses[number]["lord"]), []).append(f"第{number}宫主")
        for graha in _house_occupants(chart, number):
            result.setdefault(graha, []).append(f"第{number}宫内行星")
    for graha in topic.natural_karakas:
        result.setdefault(graha, []).append("自然指示星")
    if topic.key == "career" and chart.karakas.get("Amatyakaraka") is not None:
        graha = str(chart.karakas["Amatyakaraka"]["graha"])
        result.setdefault(graha, []).append("Amatyakaraka")
    jaimini_role = {
        "relationship": "Darakaraka",
        "children": "Putrakaraka",
        "family": "Matrikaraka",
    }.get(topic.key)
    if jaimini_role is not None and chart.karakas.get(jaimini_role) is not None:
        graha = str(chart.karakas[jaimini_role]["graha"])
        result.setdefault(graha, []).append(jaimini_role)
    return result


def _varga_role_map(chart: VedicChart, topic: RaoTopicSpec) -> dict[str, list[str]]:
    """只登记在主题分盘中实际连到主题轴线的行星职责。"""
    varga = chart.vargas[topic.varga]
    result: dict[str, list[str]] = {}
    lagna_lord = str(varga["houses"][1]["lord"])
    result.setdefault(lagna_lord, []).append(f"{topic.varga.upper()}上升主")
    for graha in _varga_house_occupants(varga, 1):
        result.setdefault(graha, []).append(f"{topic.varga.upper()}上升内行星")
    for number in topic.houses:
        house = varga["houses"][number]
        lord = str(house["lord"])
        result.setdefault(lord, []).append(f"{topic.varga.upper()}第{number}宫主")
        for graha in _varga_house_occupants(varga, number):
            result.setdefault(graha, []).append(f"{topic.varga.upper()}第{number}宫内行星")
        target_rasi = str(house["rasi"])
        grahas = varga["grahas"]
        assert isinstance(grahas, dict)
        for graha, data in grahas.items():
            if target_rasi in data.get("aspects", ()):
                result.setdefault(graha, []).append(f"{topic.varga.upper()}第{number}宫相位参与星")
    for graha in _d1_role_map(chart, topic):
        data = varga["grahas"][graha]
        vargottama = data["rasi"] == chart.grahas[graha]["rasi"]
        polarity = Polarity.POSITIVE if vargottama else _varga_polarity(data)
        if polarity is Polarity.NEUTRAL:
            continue
        result.setdefault(graha, []).append(
            f"D1角色迁移{'确认' if polarity is Polarity.POSITIVE else '受损'}"
        )
    return result


def _house_occupants(chart: VedicChart, house: int) -> list[str]:
    return [name for name, data in chart.grahas.items() if int(data["house"]) == house]


def _varga_house_occupants(varga: dict[str, object], house: int) -> list[str]:
    grahas = varga["grahas"]
    assert isinstance(grahas, dict)
    return [name for name, data in grahas.items() if int(data["house"]) == house]


def _placement_polarity(data: dict[str, object]) -> Polarity:
    if int(data["house"]) in _DUSTHANAS or str(data["dignity"]) in _WEAK_DIGNITIES:
        return Polarity.NEGATIVE
    if int(data["house"]) in _KENDRA_TRIKONA and str(data["dignity"]) in _STRONG_DIGNITIES:
        return Polarity.POSITIVE
    return Polarity.NEUTRAL


def _varga_polarity(data: dict[str, object]) -> Polarity:
    return _placement_polarity(data)


def _dignity_polarity(dignity: str) -> Polarity:
    if dignity in _STRONG_DIGNITIES:
        return Polarity.POSITIVE
    if dignity in _WEAK_DIGNITIES:
        return Polarity.NEGATIVE
    return Polarity.NEUTRAL


def _rasi_lord(rasi: str) -> str:
    from twinsky_engine._vendor.dashaflow.constants import SIGN_LORDS

    return SIGN_LORDS[rasi.title()].lower()


def _dedupe(evidence: list[Evidence]) -> list[Evidence]:
    """同一来源、判断和位置只计一次。"""
    result: dict[tuple[object, ...], Evidence] = {}
    for item in evidence:
        result.setdefault((item.source, item.claim, tuple(item.refs)), item)
    return list(result.values())
