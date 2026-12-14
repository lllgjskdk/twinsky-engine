"""性格底色的八字 × 印占合参规则。"""

from __future__ import annotations

from twinsky_engine import ids
from twinsky_engine.bazi import populate_shi_shen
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

_DAY_MASTER_TRAITS = {
    "庚": "庚金日主的行动取向偏直接、重效率与边界",
    "辛": "辛金日主更重细节、分寸与长期品质",
    "甲": "甲木日主偏向开拓、承担与向上生长",
    "乙": "乙木日主更重关系弹性、适应与持续经营",
    "丙": "丙火日主偏向表达、推动与可见的行动",
    "丁": "丁火日主更重感受、聚焦与持续照亮一个方向",
    "戊": "戊土日主偏向承担、稳定与搭建可依赖的框架",
    "己": "己土日主更重协调、照料与实际资源的安排",
    "壬": "壬水日主偏向观察环境、调度资源与保持选择空间",
    "癸": "癸水日主更重感知、细节与隐含信息的辨别",
}
_LAGNA_TRAITS = {
    "gemini": "双子上升强调信息处理、表达与多角度观察",
    "aries": "白羊上升强调先行动、后校正的推进方式",
    "taurus": "金牛上升强调稳定、节奏与可积累的安全感",
    "cancer": "巨蟹上升强调归属、保护与情绪安全边界",
    "leo": "狮子上升强调表达、担当与被看见的价值",
    "virgo": "处女上升强调分析、优化与可验证的秩序",
    "libra": "天秤上升强调关系平衡、审美与协商能力",
    "scorpio": "天蝎上升强调深度、控制感与危机中的专注",
    "sagittarius": "射手上升强调扩张、意义与更大范围的探索",
    "capricorn": "摩羯上升强调长期目标、责任与现实位置",
    "aquarius": "水瓶上升强调独立判断、群体视角与非典型路径",
    "pisces": "双鱼上升强调感受力、想象力与边界的流动性",
}
_TEN_GOD_STYLE = {
    "比肩": "保留自主判断，在对等关系中直接承担",
    "劫财": "通过竞争、联动与资源分配快速入局",
    "食神": "用表达、经验与稳定输出消化问题",
    "伤官": "先看见问题和不合理处，再通过重构与改进推进",
    "偏财": "捕捉机会、连接人与资源，并在变动中调度",
    "正财": "把需求转成可交付任务，重视持续回报与现实安排",
    "七杀": "在压力、时限与竞争中迅速收敛目标并做决断",
    "正官": "先明确规则、责任与评价标准，再稳定履行",
    "偏印": "从非标准角度研究问题，靠独立转换与专项方法找路",
    "正印": "先建立知识框架、依据与支持系统，再进入行动",
}
_TEN_GOD_OVERUSE = {
    "比肩": "过度独立而不愿求助",
    "劫财": "资源与责任边界变得模糊",
    "食神": "为保持和缓而延后直面冲突",
    "伤官": "在受限时把判断说得过快或过满",
    "偏财": "机会过多导致分散与承诺过量",
    "正财": "把自我价值过度绑定于产出与实用性",
    "七杀": "长期保持戒备，把所有事都当成时限任务",
    "正官": "过度自我审查，把规则变成内耗",
    "偏印": "不断重新研究，却延迟与现实协作",
    "正印": "等待资料或准备完整后才愿意开始",
}
_HOUSE_SELF_THEMES = {
    1: "个人主导与身份建立", 2: "积累、价值与表达", 3: "技能、沟通与主动尝试",
    4: "家庭基础与内部稳定", 5: "创造、判断与长期投入", 6: "流程、服务与解决问题",
    7: "合作、对话与他人反馈", 8: "共同资源、风险与深层调整", 9: "专业信用、意义与跨地域视野",
    10: "责任、位置与公共成果", 11: "平台、群体与所得", 12: "幕后投入、恢复与边界",
}
_MOON_PROCESSING = {
    "aries": "先快速反应，再在行动中校正感受",
    "taurus": "通过稳定节奏、可预期环境与感官安定消化情绪",
    "gemini": "把感受转成信息、对话与多角度比较",
    "cancer": "先判断安全感与归属，再决定是靠近、照料还是退回边界",
    "leo": "通过体面、认可与主动表达整理情绪",
    "virgo": "把感受拆成问题、细节和可修正步骤",
    "libra": "通过比较立场、对话和恢复关系平衡整理感受",
    "scorpio": "先内收并检验信任，确认足够安全后才表达深层感受",
    "sagittarius": "通过意义、距离和更大范围的解释重整情绪",
    "capricorn": "先分区处理责任，确认现实可控后再面对感受",
    "aquarius": "先抽离成系统与群体视角，再回到个人情绪",
    "pisces": "先吸收环境氛围与隐含信息，再靠想象、休息或边界消化",
}
_RASI_LABELS = {
    "aries": "白羊", "taurus": "金牛", "gemini": "双子", "cancer": "巨蟹",
    "leo": "狮子", "virgo": "处女", "libra": "天秤", "scorpio": "天蝎",
    "sagittarius": "射手", "capricorn": "摩羯", "aquarius": "水瓶", "pisces": "双鱼",
}
_GRAHA_LABELS = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星", "rahu": "罗睺", "ketu": "计都",
}
_RELATIONSHIP_NEEDS = {
    "venus": "持续投入、现实互惠与相处质感",
    "moon": "稳定回应与情绪可用性",
    "mars": "冲突出现时仍能直接处理问题",
    "saturn": "时间、责任与承诺的一致性",
    "sun": "相互尊重并保留清楚的决定权",
    "mercury": "信息透明与可持续沟通",
    "jupiter": "价值方向与成长空间",
    "rahu": "允许非典型选择但不牺牲边界",
    "ketu": "亲密中仍保留必要的独立空间",
}
_RELATIONSHIP_PRIORITY = (
    "venus", "moon", "mars", "saturn", "sun", "mercury", "jupiter", "rahu", "ketu",
)
_VENUS_PREFERENCES = {
    "aries": "直接、新鲜、带行动感与鲜明轮廓",
    "taurus": "材质、触感、耐用度、稳定节奏与实际舒适",
    "gemini": "信息变化、轻巧表达与持续的新鲜感",
    "cancer": "熟悉感、照料感与可以放松的私人空间",
    "leo": "体面、辨识度、仪式感与被认真对待",
    "virgo": "细节、洁净、功能性与克制的品质",
    "libra": "比例、协调、审美一致与关系中的礼貌",
    "scorpio": "深度、排他、强烈氛围与不轻易公开",
    "sagittarius": "开阔、异域、思想空间与共同探索",
    "capricorn": "长期价值、结构、可靠性与不过时",
    "aquarius": "独特、非典型、观念感与个人风格",
    "pisces": "氛围、想象、音乐感与柔软边界",
}


def analyze_character(bundle: ChartBundle) -> CrossValidation:
    """从日主／月干十神与上升／命主星建立可追溯的性格底色。"""
    bazi = _bazi_character(bundle)
    vedic = _vedic_character(bundle)
    return _reconcile_character(bundle, bazi, vedic)


def character_deep_insight(bundle: ChartBundle) -> DeepInsight:
    """把外部适应、长期输出、情绪加工与注意力轴拆成可核验模式。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    month_ref = ids.bz_stem("month")
    hour_ref = ids.bz_stem("hour")
    month_god = chart.shi_shen[month_ref]
    hour_god = chart.shi_shen[hour_ref]
    evidence = [Evidence(
        system=System.BAZI,
        claim=(
            f"月干{month_god}与时干{hour_god}分别对应外部适应和长期输出；"
            f"{month_god}过用时需留意{_TEN_GOD_OVERUSE[month_god]}"
        ),
        refs=[ids.bz_stem("day"), month_ref, hour_ref],
        polarity=Polarity.NEUTRAL,
        weight=1.0,
        source="子平规则层·日主与月时十神心性分工（待盲测）",
    )]
    vedic_clauses: list[str] = []
    if "moon" in bundle.vedic.grahas:
        moon = bundle.vedic.grahas["moon"]
        moon_rasi = str(moon["rasi"])
        refs = [ids.vd_graha("moon")]
        if "houses" in bundle.vedic.available_scope:
            refs.append(ids.vd_house(int(moon["house"])))
        evidence.append(Evidence(
            system=System.VEDIC,
            claim=f"月亮落{_RASI_LABELS[moon_rasi]}，内在感受更倾向{_MOON_PROCESSING[moon_rasi]}",
            refs=refs,
            polarity=Polarity.NEUTRAL,
            weight=0.9,
            source="吠陀规则层·月亮星座情绪加工映射（待盲测）",
        ))
        vedic_clauses.append(f"情绪上更容易{_MOON_PROCESSING[moon_rasi]}")
    if "houses" in bundle.vedic.available_scope:
        mercury_house = int(bundle.vedic.grahas["mercury"]["house"])
        rahu_house = int(bundle.vedic.grahas["rahu"]["house"])
        ketu_house = int(bundle.vedic.grahas["ketu"]["house"])
        evidence.extend([
            Evidence(
                system=System.VEDIC,
                claim=f"水星落第{mercury_house}宫，信息组织和表达会优先服务于{_HOUSE_SELF_THEMES[mercury_house]}",
                refs=[ids.vd_graha("mercury"), ids.vd_house(mercury_house)],
                polarity=Polarity.NEUTRAL,
                weight=0.9,
                source="吠陀规则层·水星落宫信息映射（待盲测）",
            ),
            Evidence(
                system=System.VEDIC,
                claim=(
                    f"罗睺计都轴落第{rahu_house}／{ketu_house}宫，注意力容易对"
                    f"{_HOUSE_SELF_THEMES[rahu_house]}过度投入，对{_HOUSE_SELF_THEMES[ketu_house]}"
                    "过快依赖熟悉经验或减少投入"
                ),
                refs=[
                    ids.vd_graha("rahu"), ids.vd_house(rahu_house),
                    ids.vd_graha("ketu"), ids.vd_house(ketu_house),
                ],
                polarity=Polarity.NEUTRAL,
                weight=0.85,
                source="吠陀规则层·Rahu Ketu 注意力轴映射（待盲测）",
            ),
        ])
        vedic_clauses.extend([
            f"信息会优先组织到{_HOUSE_SELF_THEMES[mercury_house]}中",
            (
                f"压力下可能过度投入{_HOUSE_SELF_THEMES[rahu_house]}，"
                f"却对{_HOUSE_SELF_THEMES[ketu_house]}过快依赖熟悉经验或减少投入"
            ),
        ])
    vedic_text = "；".join(vedic_clauses) or "印占时间精度不足，不扩展宫位心理判断"
    contrast = (
        "初入环境和长期投入时使用的策略一致"
        if month_god == hour_god else
        "初入环境与长期投入会切换不同策略，因而可能给人“熟悉后像另一面”的感受"
    )
    return DeepInsight(
        dimension="inner_pattern",
        title="内在运作：你在什么时候会换一套策略",
        statement=(
            "你不是在所有场景里都用同一套方式做事的人。"
            f"核心基调是{_DAY_MASTER_TRAITS[chart.day_master]}。面对外部要求时，你更倾向"
            f"{_TEN_GOD_STYLE[month_god]}；进入长期负责后，则更倾向{_TEN_GOD_STYLE[hour_god]}。"
            f"{contrast}。{vedic_text}。这些是需要按场景核验的运作假设，不是人格标签。"
        ),
        kind=InsightKind.HYPOTHESIS,
        confidence=(
            Confidence.HIGH
            if {item.system for item in evidence} == {System.BAZI, System.VEDIC}
            and "houses" in bundle.vedic.available_scope
            else Confidence.MEDIUM
        ),
        verification_questions=[
            "初入一个新环境时的你，是否和长期负责后的你明显不同？",
            f"压力升高时，是否容易出现“{_TEN_GOD_OVERUSE[month_god]}”？",
            "你对某些问题是否会长时间过度投入，却对另一类熟悉问题过早失去耐心？",
        ],
        advice=[
            "做重要决定前，先标记当下是陌生环境、长期负责还是高压情绪，再选对应策略。",
            f"当出现“{_TEN_GOD_OVERUSE[month_god]}”时，先降低承诺量，延迟不可逆决定。",
            "用具体行为反馈校验这份描述；不符合的部分直接标记为反例。",
        ],
        evidence=evidence,
    )


def hidden_pattern_deep_insight(bundle: ChartBundle) -> DeepInsight:
    """固定输出表里、驱动、关系、压力、偏好及反证六层隐性模式。"""
    bazi = bundle.bazi
    vedic = bundle.vedic
    if not bazi.shi_shen:
        populate_shi_shen(bazi)

    month_ref = ids.bz_stem("month")
    month_hidden_ref = ids.bz_hidden("month", "benqi")
    day_hidden_ref = ids.bz_hidden("day", "benqi")
    month_god = bazi.shi_shen[month_ref]
    hidden_gods = tuple(dict.fromkeys((
        bazi.shi_shen[month_hidden_ref],
        bazi.shi_shen[day_hidden_ref],
    )))
    evidence = [Evidence(
        System.BAZI,
        (
            f"月干{month_god}描述外部适应；月令与日支本气"
            f"{'、'.join(hidden_gods)}只作为较内层驱动候选"
        ),
        [ids.bz_stem("day"), month_ref, month_hidden_ref, day_hidden_ref],
        Polarity.NEUTRAL,
        1.0,
        "子平规则层·透干与藏干表里分层（待盲测）",
    )]

    surface = (
        f"{_DAY_MASTER_TRAITS[bazi.day_master]}；面对外部要求时更容易"
        f"{_TEN_GOD_STYLE[month_god]}"
    )
    hidden_drive = "、".join(_TEN_GOD_STYLE[item] for item in hidden_gods)
    relationship = "当前精度不足，不扩展宫位层的隐藏需求"
    stress = f"压力升高时需留意{_TEN_GOD_OVERUSE[month_god]}"
    preference = "审美与信息偏好只保留八字侧待核验，不使用宫位推断"
    exact_houses = "houses" in vedic.available_scope and "lagna" in vedic.available_scope

    if exact_houses:
        lagna_lord = str(vedic.houses[1]["lord"])
        lagna_lord_house = int(vedic.grahas[lagna_lord]["house"])
        surface += (
            f"；{_LAGNA_TRAITS[str(vedic.lagna_rasi)]}，命主星把第一印象连接到"
            f"{_HOUSE_SELF_THEMES[lagna_lord_house]}。这描述观察入口，不等于安静、神秘或强势的定论"
        )
        evidence.append(Evidence(
            System.VEDIC,
            f"上升与命主星第{lagna_lord_house}宫共同限定外在入口",
            [ids.vd_lagna(), ids.vd_house(1), ids.vd_graha(lagna_lord), ids.vd_house(lagna_lord_house)],
            Polarity.NEUTRAL,
            1.0,
            "BPHS·D1上升与命主星落宫",
        ))

        sun_house = int(vedic.grahas["sun"]["house"])
        surface += (
            f"；太阳把公开自我放在{_HOUSE_SELF_THEMES[sun_house]}，"
            f"{_delivery_clause(vedic, 'sun')}。这只限定自我表达的场域与稳定度，"
            "不直接等于低调或张扬"
        )
        evidence.append(Evidence(
            System.VEDIC,
            f"太阳落第{sun_house}宫，Shadbala与Baladi Avastha只修饰公开表达的稳定度",
            [ids.vd_graha("sun"), ids.vd_house(sun_house)],
            Polarity.NEUTRAL,
            0.9,
            "BPHS·D1太阳／Shadbala／Baladi Avastha",
        ))

        mercury = vedic.grahas["mercury"]
        mercury_house = int(mercury["house"])
        atmakaraka = vedic.karakas.get("Atmakaraka")
        ak_clause = ""
        private_refs = [ids.vd_graha("mercury"), ids.vd_house(mercury_house)]
        if atmakaraka is not None:
            ak = str(atmakaraka["graha"])
            ak_house = int(atmakaraka["house"])
            ak_clause = f"；Atmakaraka 又把长期自我课题连接到{_HOUSE_SELF_THEMES[ak_house]}"
            private_refs.extend([ids.vd_graha(ak), ids.vd_house(ak_house)])
        hidden_drive = (
            f"藏干层更偏向{hidden_drive}；水星把好奇心组织到"
            f"{_HOUSE_SELF_THEMES[mercury_house]}{ak_clause}。"
            f"{_delivery_clause(vedic, 'mercury')}"
        )
        evidence.append(Evidence(
            System.VEDIC,
            f"水星落第{mercury_house}宫，Atmakaraka只补充驱动场域；力量状态只修饰输出程度",
            private_refs[:4],
            Polarity.NEUTRAL,
            0.9,
            "吠陀规则层·D1水星／Atmakaraka与Shadbala／Baladi Avastha",
        ))

        occupants = [
            graha for graha in _RELATIONSHIP_PRIORITY
            if int(vedic.grahas[graha]["house"]) == 7
        ]
        seventh_lord = str(vedic.houses[7]["lord"])
        selected = occupants[:3] or [seventh_lord]
        needs = "、".join(_RELATIONSHIP_NEEDS[item] for item in selected)
        d9_clause, d9_ref = _d9_relationship_confirmation(vedic, seventh_lord)
        relationship = (
            f"D1关系轴优先需要{needs}；较可靠的“测试”是观察这些条件能否在时间、行动、"
            f"资源和冲突处理上持续成立，而不是推断会故意制造摩擦或要求服从。{d9_clause}"
        )
        relation_refs = [ids.vd_house(7), ids.vd_graha(seventh_lord)]
        if d9_ref is not None:
            relation_refs.append(d9_ref)
        evidence.append(Evidence(
            System.VEDIC,
            f"D1第七宫及宫主建立关系需求，D9只确认其长期稳定性：{d9_clause}",
            relation_refs,
            Polarity.NEUTRAL,
            1.0,
            "Rao教学法·D1关系立案—D9长期确认",
        ))

        moon_rasi = str(vedic.grahas["moon"]["rasi"])
        ketu_house = int(vedic.grahas["ketu"]["house"])
        dusthana = [
            graha for graha in _RELATIONSHIP_PRIORITY
            if int(vedic.grahas[graha]["house"]) in {6, 8, 12}
        ]
        decisive_pressure = dusthana[:2]
        pressure_participants = "、".join(
            _GRAHA_LABELS[item] for item in decisive_pressure
        ) or "无额外行星"
        stress = (
            f"压力入口由第6／8／12宫的{pressure_participants}参与；恢复更依赖"
            f"{_MOON_PROCESSING[moon_rasi]}；{_delivery_clause(vedic, 'moon')}。"
            f"计都落第{ketu_house}宫时，可能减少对"
            f"{_HOUSE_SELF_THEMES[ketu_house]}的投入；这只支持选择性抽离，不支持“享受断联”"
        )
        evidence.append(Evidence(
            System.VEDIC,
            f"尘宫参与者描述压力入口，月亮描述恢复，计都只描述抽离场域",
            [
                *(ids.vd_graha(item) for item in decisive_pressure),
                ids.vd_graha("moon"),
                ids.vd_graha("ketu"),
            ],
            Polarity.NEUTRAL,
            0.9,
            "吠陀规则层·尘宫／月亮／计都分工（待盲测）",
        ))

        venus_rasi = str(vedic.grahas["venus"]["rasi"])
        preference = (
            f"审美与欲望更偏向{_VENUS_PREFERENCES[venus_rasi]}；信息偏好更容易围绕"
            f"{_HOUSE_SELF_THEMES[mercury_house]}做深入整理。"
            f"金星的{_delivery_clause(vedic, 'venus')}。"
            "前者不等于占有欲，后者不等于一定拥有秘密账号或偏好禁忌内容"
        )
        evidence.append(Evidence(
            System.VEDIC,
            f"金星落{_RASI_LABELS[venus_rasi]}描述审美方式，水星第{mercury_house}宫描述信息场域",
            [ids.vd_graha("venus"), ids.vd_graha("mercury"), ids.vd_house(mercury_house)],
            Polarity.NEUTRAL,
            0.9,
            "吠陀规则层·金星与水星信息偏好（待盲测）",
        ))

    return DeepInsight(
        dimension="hidden_pattern",
        title="不易被看见的一面：从表现到反证",
        statement=(
            f"表面给人的印象：{surface}。\n\n"
            f"私下真正被什么驱动：{hidden_drive}。\n\n"
            f"关系中的隐藏需求与测试：{relationship}。\n\n"
            f"压力下的防御和恢复方式：{stress}。\n\n"
            f"欲望、审美与信息偏好：{preference}。\n\n"
            "核验与反例：以上均为盘面支持的行为候选；若在陌生环境、亲密关系和高压阶段"
            "长期呈现相反行为，应逐条降级，不能用其中一条符合去覆盖其他反例。"
        ),
        kind=InsightKind.HYPOTHESIS,
        confidence=Confidence.HIGH if exact_houses else Confidence.MEDIUM,
        verification_questions=[
            "初见时的你与长期熟悉后的你，最大的行为差异是什么？",
            "重要关系中，你真正反复核验的是忠诚、稳定回应、现实责任、信息透明还是决定权？",
            "压力升高时，你更常减少沟通、增加研究、维持日常节奏，还是立即向外求助？",
            "若这些描述不成立，哪一条有持续且可观察的相反证据？",
        ],
        advice=[
            "把“我就是这样”改写成具体场景、行为、触发条件和相反证据。",
            "关系判断使用持续行动、时间、资源和冲突处理核验，不制造试探。",
            "Avastha、Shadbala 与分盘只修饰既有结构，不把术语直译成秘密事实。",
        ],
        evidence=evidence,
    )


def _delivery_clause(chart: object, graha: str) -> str:
    """Shadbala 与 Baladi 只修饰兑现强弱，不创造行为内容。"""
    shadbala = getattr(chart, "shadbala", {}).get(graha, {})
    ratio = shadbala.get("strength_ratio")
    avastha = getattr(chart, "avasthas", {}).get(graha, {})
    factor = avastha.get("strength_factor")
    clauses: list[str] = []
    if not isinstance(ratio, (int, float)):
        clauses.append("当前无综合力量数据")
    elif ratio >= 1:
        clauses.append(f"综合力量比为{ratio:.2f}，较容易稳定外显")
    elif ratio >= 0.75:
        clauses.append(f"综合力量比为{ratio:.2f}，更依赖场景与训练")
    else:
        clauses.append(f"综合力量比为{ratio:.2f}，不宜夸大为始终轻松外显")

    if isinstance(factor, (int, float)):
        if factor >= 1:
            delivery = "充分兑现"
        elif factor >= 0.5:
            delivery = "部分兑现"
        else:
            delivery = "低兑现"
        clauses.append(
            f"Baladi年龄状态系数为{factor:.3g}，当前只按{delivery}修饰"
        )
    else:
        clauses.append("当前无已验证的Baladi强度数据")
    return "；".join(clauses)


def _d9_relationship_confirmation(chart: object, seventh_lord: str) -> tuple[str, str | None]:
    """D9 只确认 D1 第七宫主的长期表达，不单独产生隐藏需求。"""
    vargas = getattr(chart, "vargas", {})
    d9 = vargas.get("d9")
    if not isinstance(d9, dict):
        return "D9不可用，不追加长期确认", None
    grahas = d9.get("grahas")
    if not isinstance(grahas, dict) or seventh_lord not in grahas:
        return "D9不可用，不追加长期确认", None
    d1_rasi = str(chart.grahas[seventh_lord]["rasi"])
    d9_data = grahas[seventh_lord]
    vargottama = str(d9_data["rasi"]) == d1_rasi
    strong = str(d9_data["dignity"]) in {"exalted", "mooltrikona", "own_sign"}
    if vargottama:
        return "D9中第七宫主Vargottama，只确认这种需求更可能长期保持", ids.vd_graha(seventh_lord, "d9")
    if strong:
        return "D9中第七宫主庙旺，只确认这种需求具有较强长期承接力", ids.vd_graha(seventh_lord, "d9")
    return "D9不额外强化这一需求，仍以现实行为核验", ids.vd_graha(seventh_lord, "d9")


def _bazi_character(bundle: ChartBundle) -> DimensionResult:
    """读取日主与月干十神，避免把单一神煞作为人格定论。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    day_ref = ids.bz_stem("day")
    evidence = [Evidence(
        system=System.BAZI,
        claim=_DAY_MASTER_TRAITS.get(chart.day_master, f"{chart.day_master}日主是性格规则的基准"),
        refs=[day_ref],
        polarity=Polarity.NEUTRAL,
        weight=1.0,
        source="子平法·日主",
    )]
    month_ref = ids.bz_stem("month")
    hour_ref = ids.bz_stem("hour")
    month_ten_god = chart.shi_shen[month_ref]
    hour_ten_god = chart.shi_shen[hour_ref]
    evidence.extend([
        Evidence(
            system=System.BAZI,
            claim=f"月干{month_ten_god}显示面对外部要求时更倾向{_TEN_GOD_STYLE[month_ten_god]}",
            refs=[month_ref],
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source=f"子平规则层·{month_ten_god}外部适应映射（待盲测）",
        ),
        Evidence(
            system=System.BAZI,
            claim=f"时干{hour_ten_god}显示长期输出更倾向{_TEN_GOD_STYLE[hour_ten_god]}",
            refs=[hour_ref],
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source=f"子平规则层·{hour_ten_god}长期输出映射（待盲测）",
        ),
    ])
    contrast = (
        "外部适应与长期输出同路，行为一致性较高"
        if month_ten_god == hour_ten_god else
        "外部适应与长期输出不是同一种策略，熟悉后的表现可能与初见不同"
    )
    verdict = (
        f"{_DAY_MASTER_TRAITS[chart.day_master]}；面对外部要求时，{_TEN_GOD_STYLE[month_ten_god]}；"
        f"进入长期投入后，{_TEN_GOD_STYLE[hour_ten_god]}。{contrast}"
    )
    return DimensionResult(
        dimension="character",
        system=System.BAZI,
        verdict=verdict,
        score=0.0,
        confidence=Confidence.HIGH,
        evidence=evidence,
    )


def _vedic_character(bundle: ChartBundle) -> DimensionResult:
    """读取上升及命主星落宫，时间精度不足时拒绝使用宫位结论。"""
    chart = bundle.vedic
    if "lagna" not in chart.available_scope or "houses" not in chart.available_scope:
        return DimensionResult(
            dimension="character",
            system=System.VEDIC,
            verdict="出生时间精度不足，不能使用上升与命主星判断性格底色",
            score=0.0,
            confidence=Confidence.LOW,
            evidence=[Evidence(
                system=System.VEDIC,
                claim="上升与宫位已按时间精度关闭",
                refs=[ids.vd_graha("moon")],
                polarity=Polarity.NEUTRAL,
                weight=0.5,
                source="PROJECT.md·时间精度降级",
            )],
        )
    lord = chart.houses[1]["lord"]
    lord_ref = ids.vd_graha(lord)
    evidence = [Evidence(
        system=System.VEDIC,
        claim=_LAGNA_TRAITS.get(chart.lagna_rasi, f"{chart.lagna_rasi}上升是性格观察的第一宫基准"),
        refs=[ids.vd_lagna(), ids.vd_house(1)],
        polarity=Polarity.NEUTRAL,
        weight=1.0,
        source="BPHS·Lagna",
    )]
    lord_house = int(chart.grahas[lord]["house"])
    moon_rasi = str(chart.grahas["moon"]["rasi"])
    evidence.extend([
        Evidence(
            system=System.VEDIC,
            claim=f"命主星落第{lord_house}宫，自我定位需在{_HOUSE_SELF_THEMES[lord_house]}中建立",
            refs=[lord_ref, ids.vd_house(lord_house)],
            polarity=Polarity.NEUTRAL,
            weight=1.0,
            source="BPHS·命主星落宫",
        ),
        Evidence(
            system=System.VEDIC,
            claim=f"月亮落{_RASI_LABELS[moon_rasi]}，情绪与安全感更倾向{_MOON_PROCESSING[moon_rasi]}",
            refs=[ids.vd_graha("moon"), ids.vd_house(int(chart.grahas["moon"]["house"]))],
            polarity=Polarity.NEUTRAL,
            weight=0.9,
            source="吠陀规则层·月亮星座情绪加工映射（待盲测）",
        ),
    ])
    verdict = (
        f"{_LAGNA_TRAITS[chart.lagna_rasi]}；命主星落第{lord_house}宫，"
        f"自我定位会在{_HOUSE_SELF_THEMES[lord_house]}中持续修正；"
        f"月亮层面则{_MOON_PROCESSING[moon_rasi]}"
    )
    return DimensionResult(
        dimension="character",
        system=System.VEDIC,
        verdict=verdict,
        score=0.2,
        confidence=Confidence.HIGH,
        evidence=evidence,
    )


def _reconcile_character(
    bundle: ChartBundle,
    bazi: DimensionResult,
    vedic: DimensionResult,
) -> CrossValidation:
    """将八字的执行取向与印占的信息／互动取向合成为单一人格假设。"""
    evidence = [
        Evidence(
            system=System.BAZI,
            claim="日主与月干十神共同指向此人的行动与外部标准互动方式",
            refs=bazi.highlight[:2],
            polarity=Polarity.POSITIVE,
            weight=1.0,
            source="合参规则·行动取向",
        ),
        Evidence(
            system=System.VEDIC,
            claim="上升与命主星落宫共同指向此人的自我定位与互动方式",
            refs=vedic.highlight[:2],
            polarity=Polarity.POSITIVE,
            weight=1.0,
            source="合参规则·信息取向",
        ),
    ]
    month_god = bundle.bazi.shi_shen[ids.bz_stem("month")]
    hour_god = bundle.bazi.shi_shen[ids.bz_stem("hour")]
    moon_rasi = (
        str(bundle.vedic.grahas["moon"]["rasi"])
        if "moon" in bundle.vedic.grahas else None
    )
    moon_clause = (
        f"情绪与安全感的处理方式是：{_MOON_PROCESSING[moon_rasi]}"
        if moon_rasi in _MOON_PROCESSING else
        "情绪层面需结合现实行为继续核验"
    )
    return CrossValidation(
        dimension="character",
        status=CrossStatus.RECONCILED,
        note="两盘分别提供行动基调与互动方式，可合参为可观察的人格运作模式。",
        resolution=(
            f"核心行动基调由{bundle.bazi.day_master}日主定调；面对外部要求时会以"
            f"{month_god}策略——{_TEN_GOD_STYLE[month_god]}，长期投入则转向{hour_god}策略——"
            f"{_TEN_GOD_STYLE[hour_god]}；{moon_clause}。真正的优势是把这三层分工用在"
            "不同场景，而非要求自己始终以同一种方式反应；"
            "外部标准需被转成可执行步骤，而不是成为对自我价值的终审。"
        ),
        conditions=[
            "分别核验初入陌生环境、长期负责与高压情绪三种场景，不用单次表现定人格",
            f"当{month_god}策略过度使用时，观察是否出现“{_TEN_GOD_OVERUSE[month_god]}”",
            "结论描述可核验倾向，不替代成长经历、现实行为与个人选择",
        ],
        bazi=bazi,
        vedic=vedic,
        evidence=evidence,
    )
