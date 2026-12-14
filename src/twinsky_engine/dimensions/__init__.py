"""生活维度与吠陀分盘职责的单一注册源。"""

from twinsky_engine.schema import DimensionSpec, RegisteredDimension, VargaPolicy, VargaRole

from .character import analyze_character
from .career import analyze_career
from .children import analyze_children
from .family import analyze_family
from .health_prevention import analyze_health_prevention
from .rao_topics import (
    analyze_education,
    analyze_mobility,
    analyze_property,
    analyze_relocation,
    analyze_siblings,
)
from .relationship import analyze_relationship
from .structure import analyze_structure
from .wealth import analyze_wealth

VARGA_POLICIES = {
    "d1": VargaPolicy("d1", VargaRole.FOUNDATION, ("all",), False, 3.5),
    "d2": VargaPolicy("d2", VargaRole.TOPIC_DETAIL, ("wealth",), True, 1.0),
    "d3": VargaPolicy("d3", VargaRole.TOPIC_DETAIL, ("siblings", "initiative"), True, 1.0),
    "d4": VargaPolicy("d4", VargaRole.TOPIC_DETAIL, ("property", "residence", "relocation"), True, 0.5),
    # 扩展四盘不在 BPHS Shodashavarga 核心计分组中，故不伪造权重。
    "d5": VargaPolicy("d5", VargaRole.TOPIC_DETAIL, ("recognition", "creativity"), True, None),
    "d6": VargaPolicy("d6", VargaRole.TOPIC_DETAIL, ("health_prevention",), True, None),
    "d7": VargaPolicy("d7", VargaRole.TOPIC_DETAIL, ("children",), True, 0.5),
    "d8": VargaPolicy("d8", VargaRole.TOPIC_DETAIL, ("resilience", "change"), True, None),
    "d9": VargaPolicy("d9", VargaRole.CONFIRMATION, ("strength", "dharma", "relationship"), True, 3.0),
    "d10": VargaPolicy("d10", VargaRole.TOPIC_DETAIL, ("career",), True, 0.5),
    "d11": VargaPolicy("d11", VargaRole.TOPIC_DETAIL, ("gains", "challenges"), True, None),
    "d12": VargaPolicy("d12", VargaRole.TOPIC_DETAIL, ("parents", "lineage"), True, 0.5),
    "d16": VargaPolicy("d16", VargaRole.TOPIC_DETAIL, ("comfort", "vehicles"), True, 2.0),
    "d20": VargaPolicy("d20", VargaRole.TOPIC_DETAIL, ("spirituality", "practice"), True, 0.5),
    "d24": VargaPolicy("d24", VargaRole.TOPIC_DETAIL, ("education", "learning"), True, 0.5),
    "d27": VargaPolicy("d27", VargaRole.TOPIC_DETAIL, ("strength", "courage"), True, 0.5),
    "d30": VargaPolicy("d30", VargaRole.TOPIC_DETAIL, ("adversity", "health_prevention"), True, 1.0),
    "d40": VargaPolicy("d40", VargaRole.TOPIC_DETAIL, ("maternal_lineage",), True, 0.5),
    "d45": VargaPolicy("d45", VargaRole.TOPIC_DETAIL, ("paternal_lineage", "character"), True, 0.5),
    "d60": VargaPolicy("d60", VargaRole.TOPIC_DETAIL, ("root_pattern",), True, 4.0),
}


DIMENSIONS = {
    "chart_structure": RegisteredDimension(
        DimensionSpec(
            key="chart_structure", label="命局结构与格局",
            keywords=(
                "命格", "格局", "用神", "喜神", "忌神", "格神", "相神", "日主", "十神", "日元",
                "排盘正确", "排盘对不对", "排盘准不准", "盘面正确", "命盘正确", "命盘对不对",
                "排得对吗", "排得准吗", "排得正确", "命盘排得正确", "这个盘正确", "这个盘排对",
                "真太阳时", "太阳时", "子时换日", "排盘口径", "八字和印度占星", "八字跟印度占星",
                "八字和吠陀", "八字跟吠陀", "子平和吠陀",
            ),
            insight_dimensions=frozenset({"destiny_pattern"}), preferred_varga="d1",
            safety_boundary="只公开已实现的格局、格神、格局派用神、成败与相神事实；不混入调候、旺衰或完整喜忌。",
        ),
        analyze_structure,
    ),
    "character": RegisteredDimension(
        DimensionSpec(
            key="character", label="性格与内在模式",
            keywords=(
                "性格", "人格", "内心", "了解自己", "认识自己", "自我认知",
                "天赋", "优点", "缺点",
                "隐藏", "隐性", "癖好", "表面", "私下", "驱动", "防御", "审美", "欲望", "偏好",
                "压力", "恢复", "休息",
                "性取向", "性偏好", "性关系", "性生活", "同性恋", "异性恋", "双性恋", "无性恋",
            ),
            insight_dimensions=frozenset({"inner_pattern", "hidden_pattern"}), preferred_varga="d1",
            safety_boundary="只描述可观察的人格倾向，不做精神疾病诊断。",
        ),
        analyze_character,
    ),
    "career": RegisteredDimension(
        DimensionSpec(
            key="career", label="事业与工作",
            keywords=(
                "事业", "工作", "职业", "行业", "岗位", "职场", "上班", "就业",
                "找工作", "求职", "升职", "转行", "跳槽", "离职", "辞职", "创业",
                "副业", "面试", "单位", "编制", "体制", "考公", "公务员", "事业编",
                "最后会干什么", "最终会干什么", "以后干什么", "最后做什么", "最终做什么",
                "商业拍档", "商业合盘", "商业合作", "合伙人", "合作伙伴", "创业伙伴", "合伙", "合作",
            ),
            insight_dimensions=frozenset({"work_pattern"}),
            preferred_varga="d10", detail_vargas=("d10",),
            history_ten_gods=frozenset({"正官", "七杀"}),
            history_theme="职责、资格、组织规则与职业方向",
            forecast_profile="career",
            history_continuation_conditions=(
                "同类职责、评价标准或组织约束持续，且成果与权责仍未被明确记录时",
            ),
            history_interruption_conditions=(
                "把成果、权责、评价标准与退出条件书面化，并形成可迁移能力",
            ),
            safety_boundary="不从单一符号指定职业，不保证升职或离职。",
        ),
        analyze_career,
    ),
    "wealth": RegisteredDimension(
        DimensionSpec(
            key="wealth", label="财富与资源",
            keywords=(
                "财富", "财运", "发财", "发达", "暴富", "富贵", "赚钱", "赚大钱",
                "收入", "工资", "薪资", "薪水", "现金流", "回款", "盈利", "钱", "正财", "偏财", "财星", "横财",
                "投资", "理财", "资产", "资产配置", "资产增值", "资产负债", "破财", "分成", "利益分配", "合伙账目",
            ),
            insight_dimensions=frozenset({"resource_pattern"}), preferred_varga="d2",
            detail_vargas=("d2",), history_ten_gods=frozenset({"正财", "偏财"}),
            history_theme="资源承接、收入机会与利益分配", forecast_profile="wealth",
            history_continuation_conditions=(
                "收入、合作分配与个人承接仍混在一起，成本或退出条件继续不清时",
            ),
            history_interruption_conditions=(
                "把现金流、分配规则、风险敞口与停止条件分开管理",
            ),
            safety_boundary="不断言具体收入、资产或投资回报。",
        ),
        analyze_wealth,
    ),
    "family": RegisteredDimension(
        DimensionSpec(
            key="family", label="家庭与支持系统",
            keywords=(
                "家庭", "家里", "父母", "母亲", "父亲", "爸爸", "妈妈", "爸妈", "爸", "妈", "家人",
            ),
            insight_dimensions=frozenset({"family_pattern"}),
            preferred_varga="d12", detail_vargas=("d3", "d7", "d12"),
            history_ten_gods=frozenset({"正印", "偏印", "正财", "偏财"}),
            history_theme="家庭支持、照料责任、居住基础与资源分工",
            forecast_profile="family",
            history_continuation_conditions=(
                "照料、居住、金钱、决策权与责任分工继续混在一起时",
            ),
            history_interruption_conditions=(
                "把家庭事项拆成责任人、频率、资源与边界，并定期复核",
            ),
            safety_boundary="不推断家境、父母职业、疾病、死亡或亲属隐私；D12 不能越过 D1 立案。",
        ),
        analyze_family,
    ),
    "relationship": RegisteredDimension(
        DimensionSpec(
            key="relationship", label="感情与关系",
            keywords=(
                "关系", "感情", "恋爱", "异地恋", "异地感情", "婚姻", "伴侣", "对象", "结婚", "离婚",
                "二婚", "复婚", "分手", "正缘", "夫妻", "桃花", "合盘", "配对",
                "匹配", "相处", "配偶", "丈夫", "妻子", "老公", "老婆", "另一半",
                "男朋友", "女朋友", "婚后", "婚姻生活", "理想伴侣", "喜欢什么样的人",
            ),
            insight_dimensions=frozenset({"relationship_pattern"}), preferred_varga="d9",
            detail_vargas=("d9",),
            history_ten_gods_male=frozenset({"正财", "偏财"}),
            history_ten_gods_female=frozenset({"正官", "七杀"}),
            history_theme="关系承诺、边界与合作对象",
            forecast_profile="relationship",
            history_continuation_conditions=(
                "短期吸引继续替代责任验证，边界、资源与共同决策仍不清楚时",
            ),
            history_interruption_conditions=(
                "用持续责任、边界、资源与共同决策做阶段复盘，再决定是否加深承诺",
            ),
            safety_boundary="不断言出轨、离婚、怀孕或伴侣隐私。",
        ),
        analyze_relationship,
    ),
    "children": RegisteredDimension(
        DimensionSpec(
            key="children", label="子女、养育与传承",
            keywords=(
                "孩子", "小孩", "子女", "儿子", "女儿", "男孩", "女孩", "孩子性别", "子女性别", "生男生女",
                "生育", "养育", "育儿", "传承", "学生", "亲子", "教学",
            ),
            insight_dimensions=frozenset({"caregiving_pattern"}),
            preferred_varga="d7", detail_vargas=("d7",),
            history_ten_gods=frozenset({"食神", "伤官"}),
            history_theme="养育、教学、长期作品与后期责任",
            forecast_profile="children",
            history_continuation_conditions=(
                "养育、带人或长期作品仍由个人持续兜底且缺少交接时",
            ),
            history_interruption_conditions=(
                "把时间、资源、责任边界与可交接机制提前拆清",
            ),
            safety_boundary="不判断怀孕、生育能力、子女数量、性别或健康；D7 不能越过 D1 立案。",
        ),
        analyze_children,
    ),
    "property": RegisteredDimension(
        DimensionSpec(
            key="property", label="住所与固定资产",
            keywords=("房产", "房子", "买房", "卖房", "购房", "置业", "住所", "居住", "土地", "固定资产"),
            insight_dimensions=frozenset({"property_pattern"}), preferred_varga="d4",
            detail_vargas=("d4",),
            history_ten_gods=frozenset({"正印", "偏印", "正财", "偏财"}),
            history_theme="居住基础、固定资产资源与责任安排",
            forecast_profile="property",
            history_continuation_conditions=(
                "居住需求、现金流、权属、维护与退出责任继续混在一起时",
            ),
            history_interruption_conditions=(
                "把居住需求、出资、权属、使用、维护与退出条件逐项确认",
            ),
            safety_boundary="不判断买房时间、数量、价格、所有权或家庭资产；D4 不能越过 D1 立案。",
        ),
        analyze_property,
    ),
    "education": RegisteredDimension(
        DimensionSpec(
            key="education", label="教育与学习",
            keywords=(
                "学业", "学习", "教育", "考试", "升学", "留学", "毕业", "论文",
                "考研", "读研", "研究生", "录取", "上岸", "博士", "硕士", "学历", "课程", "证书", "资格证",
                "专业", "专业选择", "专业方向",
            ),
            insight_dimensions=frozenset({"education_pattern"}), preferred_varga="d24",
            detail_vargas=("d24",),
            history_ten_gods=frozenset({"正印", "偏印", "食神", "伤官"}),
            history_theme="学习输入、训练反馈、考试输出与知识传递",
            forecast_profile="education",
            history_continuation_conditions=(
                "学习输入与输出验证脱节，目标、反馈或备选方案仍不清楚时",
            ),
            history_interruption_conditions=(
                "把输入、练习、反馈、成果与现实截止日期组成闭环",
            ),
            safety_boundary="不保证考试、录取、学历或留学结果；D24 不能越过 D1 立案。",
        ),
        analyze_education,
    ),
    "siblings": RegisteredDimension(
        DimensionSpec(
            key="siblings", label="手足与同辈",
            keywords=("兄弟", "姐妹", "手足", "同辈"),
            insight_dimensions=frozenset({"siblings_pattern"}), preferred_varga="d3",
            detail_vargas=("d3",),
            history_ten_gods=frozenset({"比肩", "劫财"}),
            history_theme="手足同辈协作、竞争、沟通与资源边界",
            forecast_profile="siblings",
            history_continuation_conditions=(
                "同辈合作中的目标、分工、账目、信用或退出条件继续不清楚时",
            ),
            history_interruption_conditions=(
                "先用小任务验证可靠性，并把分工、账目与退出条件书面化",
            ),
            safety_boundary="不推断手足人数、性别、健康、财富、死亡或其他隐私；D3 不能越过 D1 立案。",
        ),
        analyze_siblings,
    ),
    "mobility": RegisteredDimension(
        DimensionSpec(
            key="mobility", label="交通、移动与舒适",
            keywords=("车辆", "汽车", "买车", "出行", "交通", "旅行", "移动", "舒适", "享受"),
            insight_dimensions=frozenset({"mobility_pattern"}), preferred_varga="d16",
            detail_vargas=("d16",),
            safety_boundary="不判断买车、事故、损失或具体旅行事件；D16 不能越过 D1 立案。",
        ),
        analyze_mobility,
    ),
    "relocation": RegisteredDimension(
        DimensionSpec(
            key="relocation", label="迁居与远距流动",
            keywords=(
                "迁居", "搬迁", "异地", "跨城", "出国", "海外", "国外", "国家",
                "方位", "移民", "回国", "离开家乡", "定居", "落脚", "搬家",
            ),
            insight_dimensions=frozenset({"relocation_pattern"}), preferred_varga="d4",
            detail_vargas=("d4",),
            history_theme="原居牵动、跨城与远距流动",
            forecast_profile="relocation",
            history_continuation_conditions=(
                "学习、工作、关系与居住目的仍混在一起，且现实手续尚未形成时",
            ),
            history_interruption_conditions=(
                "把意向、手续、实际离开与长期落脚分成四个节点核验",
            ),
            safety_boundary="不保证搬迁、出国或移民，不猜国家与方位；D4 不能越过 D1 立案。",
        ),
        analyze_relocation,
    ),
    "health_prevention": RegisteredDimension(
        DimensionSpec(
            key="health_prevention", label="健康与风险防范",
            keywords=(
                "健康", "身体", "疾病", "生病", "活到", "寿命", "寿元", "寿数", "长寿", "器官",
                "关节", "牙齿", "心脏", "肝胆", "睡眠", "焦虑", "健康风险", "身体风险",
                "健康管理", "医疗", "风险", "风险防范", "手术", "病症", "症状", "患病",
                "这个病", "我的病", "什么病", "哪种病", "毛病", "哪里容易出问题",
            ),
            insight_dimensions=frozenset({"risk_management_pattern"}),
            preferred_varga="d6", detail_vargas=("d6", "d30"),
            history_theme="安全余量、恢复、流程与风险管理",
            forecast_profile="risk_prevention",
            history_continuation_conditions=(
                "恢复不足、流程复核与安全余量长期缺失时",
            ),
            history_interruption_conditions=(
                "通过作息恢复、驾驶与器械规范、合同保险复核及专业医疗沟通增加安全余量",
            ),
            safety_boundary="只输出保护性建议，不判断疾病、癌种、死亡、寿命或手术。",
        ),
        analyze_health_prevention,
    ),
}


def dimension_specs() -> tuple[DimensionSpec, ...]:
    """按注册顺序返回维度配置，确保问句匹配稳定。"""
    return tuple(item.spec for item in DIMENSIONS.values())


def dimension_spec(key: str) -> DimensionSpec:
    """读取单一维度，未注册时明确拒绝。"""
    try:
        return DIMENSIONS[key].spec
    except KeyError as exc:
        raise ValueError(f"未注册的分析维度：{key!r}") from exc

__all__ = [
    "DIMENSIONS", "VARGA_POLICIES", "dimension_spec", "dimension_specs",
    "analyze_character", "analyze_career", "analyze_education", "analyze_family",
    "analyze_health_prevention", "analyze_mobility", "analyze_property", "analyze_relocation",
    "analyze_relationship", "analyze_siblings", "analyze_wealth",
]
