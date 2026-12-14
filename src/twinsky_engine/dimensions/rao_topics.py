"""住所、教育、手足与移动主题的轻量双盘纵切。"""

from __future__ import annotations

from twinsky_engine import constants, ids
from twinsky_engine.bazi import populate_shi_shen
from twinsky_engine.rao import assess_topic, signal_text, topic_for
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
    RaoSignal,
    System,
)

_BAZI_GODS = {
    "property": frozenset({"正印", "偏印", "正财", "偏财"}),
    "education": frozenset({"正印", "偏印", "食神", "伤官"}),
    "siblings": frozenset({"比肩", "劫财"}),
    "relocation": frozenset(),
}
_BAZI_THEMES = {
    "property": "印财位置只用于观察支持基础、资源承接与责任分配",
    "education": "印星与食伤位置只用于观察吸收、训练和表达方式",
    "siblings": "比劫位置只用于观察同辈协作、边界与资源分配方式",
    "relocation": "本命地支关系只用于观察原居基础与个人路径的牵动",
}
_LABELS = {
    "property": "住所与固定资产",
    "education": "教育与学习",
    "siblings": "手足与同辈",
    "mobility": "交通、移动与舒适",
    "relocation": "迁居与远距流动",
}
_BOUNDARIES = {
    "property": "不得据此断言买房时间、数量、价格、所有权或家庭资产。",
    "education": "不得据此保证考试、录取、学历或留学结果。",
    "siblings": "不得据此推断手足人数、性别、健康、财富或其他隐私。",
    "mobility": "不得据此断言买车、事故、损失或具体旅行事件。",
    "relocation": "不得据此断言必然搬迁、出国、国家、方位或身份结果。",
}
_DEEP_CONTENT = {
    "property": {
        "dimension": "property_pattern",
        "title": "住所与资产：先分清稳定基础、资源与权责",
        "template": (
            "居住基础：{bazi}。资源承接：{vedic}。"
            "权责边界：固定资产相关决定应把出资、所有权、使用权、维护责任与退出条件分开。"
            "现实核验：只用现金流、法律文件与共同决策条件确认能否落地，不从盘面推定房产事实。"
        ),
        "questions": (
            "居住选择主要受稳定感、家庭分工、工作地点还是现金流影响？",
            "共同居住或资产安排中，出资、使用、维护与退出权是否已经分开？",
        ),
        "advice": (
            "重大住所或固定资产决定先列现金流、权属、维护责任和退出方案。",
            "把居住需求与投资需求分开评估，不用命盘替代法律和财务核验。",
        ),
    },
    "education": {
        "dimension": "education_pattern",
        "title": "教育与学习：吸收、输出和训练环境要配套",
        "template": (
            "吸收方式：{bazi}。输出方式：用练习、表达、作品或考试反馈检验是否真正掌握。"
            "训练场域：{vedic}。结果边界：盘面只描述学习承接方式，不保证考试、录取、学历或留学结果。"
        ),
        "questions": (
            "学习效率最高时，更依赖系统课程、独立研究、讨论还是实际输出？",
            "目前的训练环境是否提供稳定反馈、明确标准与可累积成果？",
        ),
        "advice": (
            "把学习目标拆成输入、练习、反馈和公开成果四个环节。",
            "考试或申请决策使用真实成绩、资源、截止日期和备选方案，不以盘面代替。",
        ),
    },
    "siblings": {
        "dimension": "siblings_pattern",
        "title": "手足与同辈：协作价值取决于边界是否清楚",
        "template": (
            "协作方式：{bazi}。竞争边界：同辈关系中的资源、信用与决定权需要分别确认。"
            "沟通行动：{vedic}。现实边界：只观察协作结构，不推断手足人数、性别、健康、财富或隐私。"
        ),
        "questions": (
            "同辈合作最容易卡在目标、分工、金钱、信用还是退出方式？",
            "重要事项是否能在行动前说清责任与决定权，而不是事后补规则？",
        ),
        "advice": (
            "涉及钱、共同项目或长期承诺时，把分工、账目与退出条件书面化。",
            "将亲近程度与合作资格分开判断，先用小任务验证可靠性。",
        ),
    },
    "mobility": {
        "dimension": "mobility_pattern",
        "title": "交通与舒适：需求、成本和安全分开判断",
        "template": (
            "移动需求：{bazi}。现实承接：{vedic}。"
            "成本边界：车辆或出行选择应同时计算现金流、维护、时间与恢复成本。"
            "安全核验：八字专项规则尚未建立，本条不预测买车、事故、损失或具体旅行。"
        ),
        "questions": (
            "当前移动需求主要来自通勤、家庭责任、工作扩张还是生活舒适？",
            "现有安排的金钱、维护、时间和疲劳成本是否被完整计算？",
        ),
        "advice": (
            "车辆和高频出行决策使用预算、保险、维护记录与真实路线评估。",
            "疲劳、天气和道路条件变化时主动增加时间与安全余量。",
        ),
    },
    "relocation": {
        "dimension": "relocation_pattern",
        "title": "迁居与远距：先分清离开原居、跨城与跨境",
        "template": (
            "原居牵动：{bazi}。迁居承接：{vedic}。"
            "距离层级：第四宫只说明住所调整，第九／十二宫同时参与才增加远距或跨境候选。"
            "现实核验：用录取、签证、外派、工作地点和实际搬迁记录区分计划、跨城与跨境。"
        ),
        "questions": (
            "过去的重要迁动更接近求学、工作、关系家庭，还是单纯改善居住条件？",
            "远距计划是否已经具备录取、签证、外派或可执行的现实资源？",
        ),
        "advice": (
            "把计划、确定手续、实际离开与长期落脚分开记录，避免把意向当成迁居事实。",
            "跨境判断只在现实手续已经存在时升级，不从盘面猜国家或方位。",
        ),
    },
}


def analyze_property(bundle: ChartBundle) -> CrossValidation:
    """分析住所与固定资产的承接结构。"""
    return _analyze(bundle, "property")


def analyze_education(bundle: ChartBundle) -> CrossValidation:
    """分析学习、训练与知识传递结构。"""
    return _analyze(bundle, "education")


def analyze_siblings(bundle: ChartBundle) -> CrossValidation:
    """分析手足、同辈协作与自主行动结构。"""
    return _analyze(bundle, "siblings")


def analyze_mobility(bundle: ChartBundle) -> CrossValidation:
    """分析交通条件、移动方式与日常舒适结构。"""
    return _analyze(bundle, "mobility")


def analyze_relocation(bundle: ChartBundle) -> CrossValidation:
    """分析原居牵动、跨城与远距流动的承接结构。"""
    return _analyze(bundle, "relocation")


def detail_topic_deep_insights(bundle: ChartBundle) -> list[DeepInsight]:
    """把四个细分主题展开为可核验的固定四层内容。"""
    result: list[DeepInsight] = []
    for dimension, content in _DEEP_CONTENT.items():
        validation = _analyze(bundle, dimension)
        trace = validation.vedic.rule_trace if validation.vedic is not None else None
        promise = trace is not None and trace.d1.promise
        result.append(DeepInsight(
            dimension=str(content["dimension"]),
            title=str(content["title"]),
            statement=str(content["template"]).format(
                bazi=validation.bazi.verdict,
                vedic=validation.vedic.verdict if validation.vedic is not None else "吠陀侧不可用",
            ),
            kind=InsightKind.STRUCTURE if promise else InsightKind.HYPOTHESIS,
            confidence=validation.confidence if promise else Confidence.LOW,
            verification_questions=list(content["questions"]),
            advice=list(content["advice"]),
            evidence=validation.evidence,
        ))
    return result


def _analyze(bundle: ChartBundle, dimension: str) -> CrossValidation:
    """复用同一 D1→D9→主题分盘流程，避免四份重复规则。"""
    bazi = _bazi_result(bundle, dimension)
    vedic = _vedic_result(bundle, dimension)
    return CrossValidation(
        dimension=dimension,
        status=CrossStatus.COMPLEMENT,
        note=(
            f"八字只提供{_LABELS[dimension]}的行为背景，"
            "吠陀先过 D1 承诺门，再由 D9 与主题分盘细化。"
        ),
        bazi=bazi,
        vedic=vedic,
        resolution=(
            f"当前结论用于识别{_LABELS[dimension]}由什么方式承接、在哪里受力，"
            "必须结合真实经历与现实条件核验，不能直接翻译为具体事件。"
        ),
        conditions=[
            "主题分盘不能越过 D1 独立创造事件",
            _BOUNDARIES[dimension],
        ],
        evidence=[
            Evidence(
                System.BAZI,
                bazi.verdict,
                bazi.evidence[0].refs[:4],
                Polarity.NEUTRAL,
                bazi.evidence[0].weight,
                "合参规则·八字行为背景",
            ),
            Evidence(
                System.VEDIC,
                vedic.verdict,
                _decisive_vedic_refs(vedic),
                Polarity.NEUTRAL,
                1.0,
                "合参规则·D1 承诺与主题分盘",
            ),
        ],
    )


def _bazi_result(bundle: ChartBundle, dimension: str) -> DimensionResult:
    """八字只读取已冻结的十神映射；移动主题明确降级。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    if dimension == "mobility":
        evidence = [Evidence(
            System.BAZI,
            "八字规则层尚未建立交通工具专项判定，时柱仅作为后期行动背景而不参与方向裁决",
            [ids.bz_pillar("hour")],
            Polarity.NEUTRAL,
            0.5,
            "PROJECT.md §7.7·移动主题降级",
        )]
        return DimensionResult(
            dimension,
            System.BAZI,
            "当前八字侧无成熟的交通工具专项规则，本维度不作方向判断",
            0.0,
            Confidence.LOW,
            evidence,
        )

    if dimension == "relocation":
        relations: list[tuple[str, str, str]] = []
        for first, second in (("year", "day"), ("month", "day"), ("year", "month")):
            relation = constants.branch_relation(chart.branches[first], chart.branches[second])
            if relation is not None:
                relations.append((relation, first, second))
        if relations:
            relation, first, second = next(
                (item for item in relations if item[0] in {"六冲", "六害"}),
                relations[0],
            )
            claim = f"本命{first}支与{second}支形成{relation}，原居基础与个人路径存在牵动"
            evidence = [Evidence(
                System.BAZI, claim,
                [ids.bz_branch(first), ids.bz_branch(second)],
                Polarity.NEGATIVE if relation in {"六冲", "六害"} else Polarity.NEUTRAL,
                0.7, "子平法·地支关系的迁居背景",
            )]
            verdict = f"{claim}；只建立迁动背景，不单独断言搬家或出国"
            confidence = Confidence.MEDIUM
        else:
            evidence = [Evidence(
                System.BAZI,
                "本命未见当前冻结规则的直接原居牵动，不能据此否定现实迁居",
                [ids.bz_branch("year"), ids.bz_branch("day")],
                Polarity.NEUTRAL, 0.5, "子平法·迁居规则降级",
            )]
            verdict = "八字侧未形成直接迁居背景，只保留现实迁动核验"
            confidence = Confidence.LOW
        return DimensionResult(
            dimension, System.BAZI, verdict, 0.0, confidence, evidence,
        )

    gods = _BAZI_GODS[dimension]
    refs = _ten_god_refs(chart.shi_shen, gods)
    if refs:
        names = list(dict.fromkeys(chart.shi_shen[item] for item in refs))
        claim = f"{_BAZI_THEMES[dimension]}；盘面见{'、'.join(names)}"
        decisive = refs[:4]
        weight = 0.9
    else:
        claim = f"{_BAZI_THEMES[dimension]}；当前未见直接十神位置，不能据此否定相关经历"
        decisive = [ids.bz_pillar("month")]
        weight = 0.5
    evidence = [Evidence(
        System.BAZI,
        claim,
        decisive,
        Polarity.NEUTRAL,
        weight,
        "子平法·十神行为背景",
    )]
    return DimensionResult(
        dimension,
        System.BAZI,
        f"{_BAZI_THEMES[dimension]}，不单独预测具体事件",
        0.0,
        Confidence.MEDIUM,
        evidence,
    )


def _vedic_result(bundle: ChartBundle, dimension: str) -> DimensionResult:
    """执行统一 Rao 纵切，并公开 D1 短路结果。"""
    chart = bundle.vedic
    topic = topic_for(dimension, chart.birth.gender)
    if topic is None:
        raise ValueError(f"未登记 Rao 主题：{dimension!r}")
    if "houses" not in chart.available_scope:
        graha = topic.natural_karakas[0]
        return DimensionResult(
            dimension,
            System.VEDIC,
            f"出生时间精度不足，D1 宫位与 {topic.varga.upper()} 判断已关闭",
            0.0,
            Confidence.LOW,
            [Evidence(
                System.VEDIC,
                "当前只保留行星星座位置，不能据此建立主题宫位承诺",
                [ids.vd_graha(graha)],
                Polarity.NEUTRAL,
                0.5,
                "PROJECT.md·时间精度降级",
            )],
        )

    rao = assess_topic(chart, topic)
    evidence = [*rao.d1.evidence, *rao.d1.afflictions, *rao.evidence]
    if rao.d1.promise:
        verdict = (
            f"D1 {_LABELS[dimension]}承诺成立；"
            f"{topic.varga.upper()} {signal_text(rao.signal)}"
        )
    else:
        verdict = (
            f"D1 {_LABELS[dimension]}承诺门未通过；"
            f"{topic.varga.upper()} 不参与立案"
        )
    score = {
        RaoSignal.CONFIRM: 0.25,
        RaoSignal.DAMAGE: -0.2,
        RaoSignal.QUALIFY: 0.0,
        RaoSignal.NULL: 0.0,
    }[rao.signal]
    return DimensionResult(
        dimension,
        System.VEDIC,
        verdict,
        score,
        Confidence.MEDIUM,
        evidence,
        rule_trace=rao,
    )


def _ten_god_refs(shi_shen: dict[str, str], gods: frozenset[str]) -> list[str]:
    """按透干、月令藏干、其他藏干返回决定性位置。"""
    ordered = [
        *(ids.bz_stem(pillar) for pillar in ("month", "hour", "year")),
        *(ids.bz_hidden("month", layer) for layer in ("benqi", "zhongqi", "yuqi")),
        *(
            ids.bz_hidden(pillar, layer)
            for pillar in ("hour", "day", "year")
            for layer in ("benqi", "zhongqi", "yuqi")
        ),
    ]
    return [item for item in ordered if shi_shen.get(item) in gods]


def _decisive_vedic_refs(result: DimensionResult) -> list[str]:
    """合参只圈选第一条决定性 D1 证据，避免高亮整个盘。"""
    if result.rule_trace is not None:
        evidence = [
            *result.rule_trace.d1.afflictions,
            *result.rule_trace.d1.evidence,
        ]
        if evidence:
            return evidence[0].refs[:4]
    return result.evidence[0].refs[:4]
