"""健康与风险防范：只输出安全余量和现实管理，不诊断或预言事件。"""

from __future__ import annotations

from itertools import combinations

from twinsky_engine import constants, ids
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

_HOUSE_THEMES = {
    6: "日常维护、流程、服务与问题处理",
    8: "共同风险、长期保障与危机预案",
    12: "恢复、睡眠、幕后消耗与求助边界",
}
_LIFE_FIELDS = {
    1: "个人节奏与自我管理", 2: "日常资源、饮食与表达",
    3: "通勤、沟通与日常行动", 4: "居住基础与家庭内部安排",
    5: "长期投入、创造与判断", 6: "日常维护、流程与问题处理",
    7: "合作、陪同与对外协商", 8: "共同风险、保障与应急预案",
    9: "专业建议、长程出行与规则", 10: "工作责任与公共角色",
    11: "团队、支持网络与长期计划", 12: "睡眠、恢复、幕后消耗与求助",
}

# 传统占星身体区域对应，只用于生成观察清单，不代表医学上的器官诊断。
_BODY_AREAS = {
    "sun": "头部、眼睛与循环耐力",
    "moon": "睡眠、体液节律与胃部舒适",
    "mars": "肌肉、软组织与急性劳损",
    "mercury": "神经张力、皮肤与动作协调",
    "jupiter": "消化代谢与肝胆区域",
    "venus": "泌尿生殖区域与糖脂摄取",
    "saturn": "骨骼、牙齿、脊柱与关节",
    "rahu": "难以归类或反复变化的身体感受",
    "ketu": "局部敏感、麻木感或恢复断续",
}
_GRAHA_NAMES = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星",
    "rahu": "罗睺", "ketu": "计都",
}
_STRAINED_DIGNITIES = frozenset({"debilitated", "great_enemy", "enemy"})
_HEALTH_DETAIL_VARGAS = ("d6", "d30")
_RISK_HOUSES = frozenset({6, 8, 12})


def analyze_health_prevention(bundle: ChartBundle) -> CrossValidation:
    """整合本命节奏张力与 D1 风险管理宫位，只生成保护性结论。"""
    bazi = _bazi_prevention(bundle)
    vedic = _vedic_prevention(bundle)
    body_areas = _body_area_candidates(bundle)
    detail_evidence = _varga_health_evidence(bundle)
    area_text = _body_area_text(body_areas)
    detail_text = _varga_health_text(detail_evidence)
    return CrossValidation(
        dimension="health_prevention",
        status=CrossStatus.COMPLEMENT,
        note="八字用于识别节奏与协调张力，D1 用于拆分维护、保障和恢复场域。",
        resolution=(
            "风险管理应分成四层：日常作息与恢复、驾驶／器械与工作流程、合同保险与应急预案、"
            f"真实病史与专业医疗沟通。{area_text}"
            f"{detail_text}"
            "盘面只能整理观察顺序，不能识别具体疾病或必然意外。"
        ),
        conditions=[
            "身体区域仅为传统象征候选，不输出疾病、癌种、死亡、寿命、怀孕、手术或必然意外",
            "家族病史进入医学风险评估；驾驶、器械、合同与保险按现实规则管理",
            "未命中规则信号不代表绝对安全",
        ],
        bazi=bazi,
        vedic=vedic,
        evidence=[
            Evidence(
                System.BAZI,
                bazi.verdict,
                _decisive_refs(bazi.evidence),
                Polarity.NEUTRAL, 0.65, "产品安全规则·八字节奏管理",
            ),
            Evidence(
                System.VEDIC,
                vedic.verdict,
                _decisive_refs(vedic.evidence),
                Polarity.NEUTRAL, 0.65, "产品安全规则·D1 维护保障恢复",
            ),
            *[item[2] for item in body_areas],
            *detail_evidence,
        ],
    )


def health_prevention_deep_insight(bundle: ChartBundle) -> DeepInsight:
    """将风险防范拆成维护、保障、恢复与专业升级四层。"""
    bazi = _bazi_prevention(bundle)
    vedic = _vedic_prevention(bundle)
    bazi_item = next(
        (item for item in bazi.evidence if "形成" in item.claim),
        bazi.evidence[0],
    )
    evidence = [Evidence(
        bazi_item.system, bazi_item.claim, bazi_item.refs[:4],
        bazi_item.polarity, bazi_item.weight, bazi_item.source,
    )]
    vedic_by_house: dict[int, Evidence] = {}
    for number in (6, 8, 12):
        item = next((candidate for candidate in vedic.evidence if f"第{number}宫主" in candidate.claim), None)
        if item is not None:
            vedic_by_house[number] = item
            evidence.append(Evidence(
                item.system, item.claim, item.refs[:4],
                item.polarity, item.weight, item.source,
            ))
    if len(vedic_by_house) == 3:
        landings: dict[int, int] = {}
        for number in (6, 8, 12):
            lord = str(bundle.vedic.houses[number]["lord"])
            landings[number] = int(bundle.vedic.grahas[lord]["house"])
        maintenance = f"{_HOUSE_THEMES[6]}需在{_LIFE_FIELDS[landings[6]]}中落实"
        protection = f"{_HOUSE_THEMES[8]}需在{_LIFE_FIELDS[landings[8]]}中建立"
        recovery = f"{_HOUSE_THEMES[12]}需在{_LIFE_FIELDS[landings[12]]}中安排"
    else:
        maintenance = "宫位已按出生时间精度关闭，日常维护只按现实作息与工作负荷管理"
        protection = "保险、合同、紧急联系与家族史记录按现实需要建立"
        recovery = "恢复质量通过睡眠、精力和日常功能自查"
    body_areas = _body_area_candidates(bundle)
    evidence.extend(item[2] for item in body_areas)
    detail_evidence = _varga_health_evidence(bundle)
    evidence.extend(detail_evidence)
    area_text = _body_area_text(body_areas)
    detail_text = _varga_health_text(detail_evidence)
    return DeepInsight(
        dimension="risk_management_pattern",
        title="健康防范：维护、保障、恢复与专业升级",
        statement=(
            f"日常维护：{maintenance}。保障预案：{protection}。"
            f"恢复边界：{recovery}。身体区域观察：{area_text}{detail_text}"
            "这些只是传统象征排序，不是器官疾病判断。专业升级：一旦出现持续症状、功能受损、"
            "家族史风险或安全事件，直接进入医疗、法律、保险或职业安全流程。"
            "命盘只用于整理安全清单，不能识别疾病、手术或意外。"
        ),
        kind=InsightKind.PROTECTIVE,
        confidence=Confidence.MEDIUM,
        verification_questions=[
            "过去半年的睡眠、精力和日常功能是稳定、波动，还是持续下降？",
            "驾驶、器械、合同、保险和紧急联系中，哪一项当前没有明确流程？",
            "候选身体区域是否有持续或反复的功能变化、已知家族史，且尚未与合格专业人员沟通？",
        ],
        advice=[
            "先做一张现实风险清单：作息、驾驶器械、合同保险、家族史与紧急联系。",
            "连续记录睡眠、精力和功能变化，不用流年名称代替症状记录。",
            "有持续症状、突发恶化或功能受损时及时就医；若关节疼痛、肿胀、僵硬或活动受限持续或反复出现，按现实症状就医，不以盘面决定检查；紧急情况使用当地急救系统。",
            "将所有命理时间窗口只翻译为增加安全余量，不取消日常预防或专业建议。",
        ],
        evidence=evidence,
    )


def _bazi_prevention(bundle: ChartBundle) -> DimensionResult:
    """只把本命地支合冲害解释为节奏与边界协调成本。"""
    branches = bundle.bazi.branches
    interactions: list[tuple[str, str, str]] = []
    for first, second in combinations(("year", "month", "day", "hour"), 2):
        relation = constants.branch_relation(branches[first], branches[second])
        if relation is not None:
            interactions.append((relation, first, second))
    evidence = [Evidence(
        System.BAZI,
        "月令与日主只作为生活节奏、负荷和恢复管理的观察基准",
        [ids.bz_stem("day"), ids.bz_branch("month")],
        Polarity.NEUTRAL, 0.65, "健康防范边界·八字",
    )]
    if interactions:
        relation, first, second = next(
            (
                item for item in interactions
                if item[0] in {"六冲", "六害"}
            ),
            interactions[0],
        )
        evidence.append(Evidence(
            System.BAZI,
            f"本命{first}支与{second}支形成{relation}，只提示节奏、责任与边界需要更多协调",
            [ids.bz_branch(first), ids.bz_branch(second)],
            Polarity.NEGATIVE if relation in {"六冲", "六害"} else Polarity.NEUTRAL,
            0.7, "渊海子平·地支合冲害的保护性使用",
        ))
    return DimensionResult(
        "health_prevention", System.BAZI,
        (
            "八字只能提示生活节奏与协调负荷；有合冲害时应增加恢复、流程检查与行动余量，"
            "不能识别疾病、癌种、寿命或意外"
        ),
        0.0, Confidence.MEDIUM, evidence,
    )


def _vedic_prevention(bundle: ChartBundle) -> DimensionResult:
    """用 D1 六、八、十二宫拆分维护、保障与恢复，不套用疾病名称。"""
    chart = bundle.vedic
    if "houses" not in chart.available_scope:
        return DimensionResult(
            "health_prevention", System.VEDIC,
            "出生时间精度不足，风险管理宫位判断已关闭；仍以真实病史和专业建议为准",
            0.0, Confidence.LOW, [Evidence(
                System.VEDIC,
                "第六、八、十二宫已按时间精度关闭",
                [ids.vd_graha("moon")],
                Polarity.NEUTRAL, 0.5, "PROJECT.md·时间精度降级",
            )],
        )
    evidence: list[Evidence] = []
    clauses: list[str] = []
    for number in (6, 8, 12):
        lord = str(chart.houses[number]["lord"])
        landing = int(chart.grahas[lord]["house"])
        clauses.append(f"第{number}宫主落第{landing}宫，{_HOUSE_THEMES[number]}连接该现实场域")
        evidence.append(Evidence(
            System.VEDIC,
            clauses[-1],
            [ids.vd_house(number), ids.vd_graha(lord), ids.vd_house(landing)],
            Polarity.NEUTRAL, 0.65, f"BPHS·D1 第{number}宫主的保护性使用",
        ))
    return DimensionResult(
        "health_prevention", System.VEDIC,
        "；".join(clauses) + "；这些宫位只用于风险沟通和恢复规划，不用于诊断",
        0.0, Confidence.MEDIUM, evidence,
    )


def _body_area_candidates(bundle: ChartBundle) -> list[tuple[str, float, Evidence]]:
    """按 D1 六八十二宫的实际职责排序身体区域，最多返回三个候选。"""
    chart = bundle.vedic
    if "houses" not in chart.available_scope:
        return []
    scores: dict[str, float] = {}
    refs: dict[str, list[str]] = {}
    roles: dict[str, list[str]] = {}
    for number in (6, 8, 12):
        lord = str(chart.houses[number]["lord"])
        scores[lord] = scores.get(lord, 0.0) + 1.0
        refs.setdefault(lord, []).extend([ids.vd_house(number), ids.vd_graha(lord)])
        roles.setdefault(lord, []).append(f"第{number}宫主")
        for graha, data in chart.grahas.items():
            if int(data["house"]) != number:
                continue
            scores[graha] = scores.get(graha, 0.0) + 0.7
            refs.setdefault(graha, []).extend([ids.vd_house(number), ids.vd_graha(graha)])
            roles.setdefault(graha, []).append(f"第{number}宫内行星")
    for graha in scores:
        data = chart.grahas[graha]
        if str(data.get("dignity", "neutral")) in _STRAINED_DIGNITIES:
            scores[graha] += 0.35
        if int(data["house"]) in {6, 8, 12}:
            scores[graha] += 0.2
    ranked = sorted(scores, key=lambda name: (-scores[name], name))[:3]
    result: list[tuple[str, float, Evidence]] = []
    for graha in ranked:
        area = _BODY_AREAS[graha]
        decisive_refs = list(dict.fromkeys(refs[graha]))[:4]
        claim = (
            f"{_GRAHA_NAMES[graha]}承担{'、'.join(dict.fromkeys(roles[graha]))}，"
            f"传统对应只把{area}列为优先观察区域"
        )
        result.append((area, scores[graha], Evidence(
            System.VEDIC,
            claim,
            decisive_refs,
            Polarity.NEUTRAL,
            0.65,
            "传统 Jyotish 身体区域对应·仅作保护性观察",
        )))
    return result


def _body_area_text(candidates: list[tuple[str, float, Evidence]]) -> str:
    """把区域候选写成明确的非诊断提示。"""
    if not candidates:
        return "出生时间精度不足，不生成身体区域候选。"
    labels = "、".join(item[0] for item in candidates)
    return f"传统对应优先观察{labels}；没有现实症状时不据此推定异常。"


def _varga_health_evidence(bundle: ChartBundle) -> list[Evidence]:
    """将 D6/D30 作为保护性细化证据，不让主题分盘独立建立疾病结论。"""
    chart = bundle.vedic
    evidence: list[Evidence] = []
    for varga in _HEALTH_DETAIL_VARGAS:
        data = chart.vargas.get(varga)
        if not isinstance(data, dict) or not isinstance(data.get("grahas"), dict):
            continue
        scored: list[tuple[float, str, int]] = []
        for graha, placement in data["grahas"].items():
            house = int(placement.get("house", 0))
            if house not in _RISK_HOUSES:
                continue
            score = 1.0
            if str(placement.get("dignity", "neutral")) in _STRAINED_DIGNITIES:
                score += 0.25
            scored.append((score, str(graha), house))
        if not scored:
            continue
        _, graha, house = sorted(scored, key=lambda item: (-item[0], item[1]))[0]
        area = _BODY_AREAS.get(graha)
        if area is None:
            continue
        evidence.append(Evidence(
            System.VEDIC,
            (
                f"{varga.upper()} 中{_GRAHA_NAMES.get(graha, graha)}落第{house}宫，"
                f"传统细化优先观察{area}；只用于保护性清单，不等于疾病判断"
            ),
            [ids.vd_house(house, varga), ids.vd_graha(graha, varga)],
            Polarity.NEUTRAL,
            0.55,
            f"传统 Jyotish·{varga.upper()} 健康细化·保护性使用",
        ))
    return evidence


def _varga_health_text(evidence: list[Evidence]) -> str:
    """把主题分盘细化压缩为一条不诊断的公开说明。"""
    if not evidence:
        return ""
    return "主题分盘细化仅用于调整观察顺序，不单独建立疾病、手术或寿命判断。"


def _decisive_refs(evidence: list[Evidence]) -> list[str]:
    """健康防范合参只高亮第一条实际规则证据。"""
    return evidence[0].refs[:4]
