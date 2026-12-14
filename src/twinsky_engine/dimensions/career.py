"""事业与职业承接的八字 × 印占合参规则。"""

from __future__ import annotations

from twinsky_engine import ids
from twinsky_engine.bazi import populate_shi_shen
from twinsky_engine.rao import CAREER_TOPIC, assess_topic, signal_text
from twinsky_engine.vedic import verified_strength_ratio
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

_CAREER_GOD_THEMES = {
    "正官": "在清晰标准、职责与组织信用中建立位置",
    "七杀": "在竞争、时限与高压任务中形成决断力",
    "食神": "把知识、技术或经验转化为稳定输出",
    "伤官": "通过改进、表达与解决低效问题创造空间",
    "正财": "围绕可交付成果、客户需求与持续经营推进",
    "偏财": "通过项目、资源连接与机会识别扩大边界",
    "正印": "依靠专业知识、资质与系统学习积累信用",
    "偏印": "通过研究、抽象能力与非标准问题建立壁垒",
    "比肩": "以自主负责、同侪协作与稳定执行推进",
    "劫财": "在竞争与合作分工中争取主导权和资源",
}
_CAREER_GOD_TAGS = {
    "正官": {"structure"}, "七杀": {"structure"},
    "食神": {"output"}, "伤官": {"output"},
    "正财": {"resource"}, "偏财": {"resource"},
    "正印": {"expertise"}, "偏印": {"expertise"},
    "比肩": {"independence"}, "劫财": {"independence"},
}
_HOUSE_THEMES = {
    1: "个人主导与自我品牌", 2: "知识、表达与可积累资源", 3: "技能、沟通与主动开拓",
    4: "组织基础、内部管理与稳定建设", 5: "创造、教育与判断输出", 6: "服务、流程与复杂问题处理",
    7: "客户、合作与公众接口", 8: "风险、研究与他人资源", 9: "高等知识、规则与跨地域视野",
    10: "管理责任、职业位置与公共成果", 11: "平台、人脉与规模化所得", 12: "幕后机构、跨境与长期投入",
}
_HOUSE_TAGS = {
    1: {"independence"}, 2: {"resource", "expertise"}, 3: {"output", "independence"},
    4: {"structure"}, 5: {"output", "expertise"}, 6: {"structure"},
    7: {"resource", "independence"}, 8: {"resource", "expertise"}, 9: {"expertise"},
    10: {"structure"}, 11: {"resource", "output"}, 12: {"expertise"},
}
_TAG_JUDGMENTS = {
    "structure": "把职责、流程和可衡量结果做成长期信用",
    "output": "把表达、技术或方法沉淀为可复用的专业产出",
    "resource": "在客户、项目、平台与资源配置中建立可持续位置",
    "expertise": "通过深专业、资质或研究能力形成不易替代的壁垒",
    "independence": "保留自主决策空间，并用明确协作规则放大个人能力",
}
_GRAHA_NAMES = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星", "rahu": "罗睺", "ketu": "计都",
}


def analyze_career(bundle: ChartBundle) -> CrossValidation:
    """综合职业能力方式、落地场域和长期承接条件。"""
    bazi = _bazi_career(bundle)
    vedic = _vedic_career(bundle)
    chart = bundle.bazi
    month_god = chart.shi_shen[ids.bz_stem("month")]
    hour_god = chart.shi_shen[ids.bz_stem("hour")]
    bazi_tags = _CAREER_GOD_TAGS[month_god] | _CAREER_GOD_TAGS[hour_god]

    shared_tags: set[str] = set()
    tenth_house = 0
    tenth_ratio: float | None = None
    amk_house: int | None = None
    if "houses" in bundle.vedic.available_scope:
        tenth_lord = str(bundle.vedic.houses[10]["lord"])
        tenth_house = int(bundle.vedic.grahas[tenth_lord]["house"])
        tenth_ratio = verified_strength_ratio(bundle.vedic, tenth_lord)
        amatyakaraka = bundle.vedic.karakas.get("Amatyakaraka")
        amk_house = int(amatyakaraka["house"]) if amatyakaraka is not None else None
        vedic_tags = set(_HOUSE_TAGS[tenth_house])
        if amk_house is not None:
            vedic_tags.update(_HOUSE_TAGS[amk_house])
        shared_tags = bazi_tags & vedic_tags

    if shared_tags:
        primary_tag = _ordered_tag(shared_tags)
        status = CrossStatus.CONVERGE
        bridge = "两盘对这条复利路径给出同向信号"
    else:
        primary_tag = _ordered_tag(bazi_tags)
        status = CrossStatus.RECONCILED
        vedic_context = _HOUSE_THEMES.get(tenth_house, "现实职业场域")
        bridge = (
            f"八字更强调能力的使用方式，印占更强调{vedic_context}这一落地场域；"
            "两者属于方法与场景的分工，并非互相否定"
        )

    arena = (
        f"第十宫主把事业连到{_HOUSE_THEMES[tenth_house]}"
        if tenth_house else
        "出生时间精度不足，不使用十宫落点指定事业场域"
    )
    capital = _TAG_JUDGMENTS[primary_tag]
    if tenth_ratio is not None and tenth_ratio < 1.0:
        bottleneck = "十宫主力量比未达基准，能力需通过环境、团队、流程和可验证成果才能稳定承接"
    elif not shared_tags:
        bottleneck = "能力使用方式与现实承接场域不同层，需要用作品、指标或资质建立翻译桥梁"
    else:
        bottleneck = "两盘主线同向，主要瓶颈转为是否能持续留下作品、指标、客户、资质或方法论"
    resolution = (
        f"环境：月干{month_god}提示{_CAREER_GOD_THEMES[month_god]}。"
        f"价值创造：时干{hour_god}提示{_CAREER_GOD_THEMES[hour_god]}。"
        f"承接场域：{arena}"
        + (f"，事业执行指示星补充指向{_HOUSE_THEMES[amk_house]}" if amk_house else "")
        + f"。复利资产：{capital}。主要瓶颈：{bottleneck}。"
        + f"{bridge}。现阶段应先建立可验证成果，再判断具体行业和职位。"
    )
    return CrossValidation(
        dimension="career",
        status=status,
        note="八字说明职业能力如何使用，印占说明这些能力在哪类场域更容易被承接。",
        resolution=resolution,
        conditions=[
            "职业判断以实际职责、工作环境和可沉淀能力核验，不由单一十神指定行业",
            "比较机会时同时检查成长性、责任边界、评价标准与长期可迁移能力",
            "D10 盘面已按固定公式档案开放；事业先过 D1 承诺门，再由 D9 复核强度、D10 细化承接，任何分盘不得越过 D1 单独立案",
        ],
        bazi=bazi,
        vedic=vedic,
        evidence=[
            Evidence(
                system=System.BAZI,
                claim=f"月干{month_god}与时干{hour_god}共同定义职业能力的使用方式",
                refs=[ids.bz_stem("month"), ids.bz_stem("hour")],
                polarity=Polarity.NEUTRAL,
                weight=1.0,
                source="子平法·月干时干职业观察",
            ),
            Evidence(
                system=System.VEDIC,
                claim="第十宫主与 Amatyakaraka 定义事业落点和角色承接方式",
                refs=vedic.highlight[:4],
                polarity=Polarity.NEUTRAL,
                weight=1.0,
                source="BPHS·第十宫与 Jaimini·Amatyakaraka",
            ),
        ],
    )


def _bazi_career(bundle: ChartBundle) -> DimensionResult:
    """读取月干与时干，并识别压力、输出、资源和专业路径。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    month_ref = ids.bz_stem("month")
    hour_ref = ids.bz_stem("hour")
    month_god = chart.shi_shen[month_ref]
    hour_god = chart.shi_shen[hour_ref]
    evidence = [
        Evidence(
            system=System.BAZI,
            claim=f"月干为{month_god}，职业环境倾向于{_CAREER_GOD_THEMES[month_god]}",
            refs=[month_ref],
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source="子平法·月干",
        ),
        Evidence(
            system=System.BAZI,
            claim=f"时干为{hour_god}，长期输出倾向于{_CAREER_GOD_THEMES[hour_god]}",
            refs=[hour_ref],
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source="子平法·时干",
        ),
    ]
    shared = _CAREER_GOD_TAGS[month_god] & _CAREER_GOD_TAGS[hour_god]
    score = 0.35 if shared else 0.15
    verdict = (
        f"职业环境侧重{_CAREER_GOD_THEMES[month_god]}；"
        f"长期落点侧重{_CAREER_GOD_THEMES[hour_god]}"
    )
    return DimensionResult("career", System.BAZI, verdict, score, Confidence.HIGH, evidence)


def _vedic_career(bundle: ChartBundle) -> DimensionResult:
    """以十宫主、十宫行星、Amatyakaraka 与力量指标描述事业场域。"""
    chart = bundle.vedic
    if "houses" not in chart.available_scope:
        return DimensionResult(
            "career",
            System.VEDIC,
            "出生时间精度不足，事业宫位判断已关闭",
            0.0,
            Confidence.LOW,
            [Evidence(
                system=System.VEDIC,
                claim="第十宫已按时间精度关闭",
                refs=[ids.vd_graha("sun")],
                polarity=Polarity.NEUTRAL,
                weight=0.5,
                source="PROJECT.md·时间精度降级",
            )],
        )

    rao = assess_topic(chart, CAREER_TOPIC)
    tenth_lord = str(chart.houses[10]["lord"])
    tenth_house = int(chart.grahas[tenth_lord]["house"])
    tenth_grahas = [
        name for name, graha in chart.grahas.items()
        if int(graha["house"]) == 10
    ]
    evidence = [Evidence(
        system=System.VEDIC,
        claim=(
            f"第十宫主{_GRAHA_NAMES[tenth_lord]}落第{tenth_house}宫，"
            f"事业通过{_HOUSE_THEMES[tenth_house]}承接"
        ),
        refs=[ids.vd_house(10), ids.vd_graha(tenth_lord), ids.vd_house(tenth_house)],
        polarity=Polarity.NEUTRAL,
        weight=1.0,
        source="BPHS·第十宫主落宫",
    )]
    if tenth_grahas:
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=f"第十宫有{'、'.join(_GRAHA_NAMES[item] for item in tenth_grahas)}，职业位置具有更直接的行星参与",
            refs=[ids.vd_house(10), *(ids.vd_graha(item) for item in tenth_grahas[:3])],
            polarity=Polarity.NEUTRAL,
            weight=0.85,
            source="BPHS·第十宫行星",
        ))
    amatyakaraka = chart.karakas.get("Amatyakaraka")
    amk_clause = ""
    if amatyakaraka is not None:
        amk = str(amatyakaraka["graha"])
        amk_house = int(amatyakaraka["house"])
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=f"Amatyakaraka 为{_GRAHA_NAMES[amk]}并落第{amk_house}宫，执行角色连接{_HOUSE_THEMES[amk_house]}",
            refs=[ids.vd_graha(amk), ids.vd_house(amk_house)],
            polarity=Polarity.NEUTRAL,
            weight=0.9,
            source="Jaimini·Amatyakaraka",
        ))
        amk_clause = f"；事业执行指示星补充指向{_HOUSE_THEMES[amk_house]}"
    evidence.extend(rao.d1.evidence)
    evidence.extend(rao.d1.afflictions)
    evidence.extend(rao.evidence)
    ratio = verified_strength_ratio(chart, tenth_lord)
    strength_clause = (
        f"；十宫主力量比为 {ratio:.2f}，"
        + ("承接力达到基准" if ratio >= 1.0 else "需要通过环境、团队和长期积累补足承接力")
        if ratio is not None else ""
    )
    rao_clause = (
        "D1 事业承诺成立" if rao.d1.promise else "D1 事业承诺门未通过，D10 不参与立案"
    )
    verdict = (
        f"第十宫主{_GRAHA_NAMES[tenth_lord]}落第{tenth_house}宫，事业主场连接{_HOUSE_THEMES[tenth_house]}"
        f"{amk_clause}{strength_clause}；"
        f"{rao_clause}；{signal_text(rao.signal)}"
    )
    return DimensionResult(
        "career", System.VEDIC, verdict, 0.3 if ratio is not None and ratio >= 1.0 else 0.1,
        Confidence.HIGH, evidence, rule_trace=rao,
    )


def _ordered_tag(tags: set[str]) -> str:
    """以固定顺序选择合参主线，避免集合遍历造成结果漂移。"""
    for tag in ("expertise", "structure", "output", "resource", "independence"):
        if tag in tags:
            return tag
    return "structure"
