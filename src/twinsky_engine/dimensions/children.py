"""子女、养育、教学与长期创造主题的双盘规则。"""

from __future__ import annotations

from twinsky_engine import ids
from twinsky_engine.bazi import populate_shi_shen
from twinsky_engine.rao import CHILDREN_TOPIC, assess_topic, signal_text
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

_OUTPUT_GODS = frozenset({"食神", "伤官"})
_HOUSE_THEMES = {
    1: "个人身份", 2: "家庭资源与表达", 3: "技能、沟通与行动",
    4: "居住、安全感与家庭基础", 5: "创造、教育与长期投入", 6: "日常照料与问题处理",
    7: "合作与共同养育", 8: "共同资源与深层责任", 9: "教育、价值观与传承",
    10: "职业责任与公共成果", 11: "圈层、长期目标与所得", 12: "幕后付出与恢复边界",
}


def analyze_children(bundle: ChartBundle) -> CrossValidation:
    """用八字食伤／时柱与 D1 第五宫建立可核验的养育主判断。"""
    bazi = _bazi_children(bundle)
    vedic = _vedic_children(bundle)
    return _reconcile_children(bazi, vedic)


def _bazi_children(bundle: ChartBundle) -> DimensionResult:
    """识别食伤透藏，并把时柱作为后期责任的基准位置。"""
    chart = bundle.bazi
    if not chart.shi_shen:
        populate_shi_shen(chart)
    hour_refs = [ids.bz_pillar("hour"), ids.bz_stem("hour"), ids.bz_branch("hour")]
    output_refs = _refs_by_ten_gods(chart.shi_shen, _OUTPUT_GODS)
    exposed_ids = {ids.bz_stem(pillar) for pillar in ("year", "month", "hour")}
    exposed = [item for item in output_refs if item in exposed_ids]
    evidence = [Evidence(
        system=System.BAZI,
        claim=f"时柱天干为{chart.shi_shen[ids.bz_stem('hour')]}，用于观察后期责任、输出与养育方式",
        refs=hour_refs,
        polarity=Polarity.NEUTRAL,
        weight=1.0,
        source="子平法·时柱子女与后期责任",
    )]
    if output_refs:
        present = list(dict.fromkeys(chart.shi_shen[item] for item in output_refs))
        evidence.append(Evidence(
            system=System.BAZI,
            claim=(
                f"食伤系统见{'、'.join(present)}，"
                f"{'透干而表达与培育倾向较显性' if exposed else '藏于地支而需经现实责任或阶段触发显现'}"
            ),
            refs=[*exposed, *(item for item in output_refs if item not in exposed)][:4],
            polarity=Polarity.NEUTRAL,
            weight=0.9,
            source="子平法·食伤为子女与输出",
        ))
    else:
        evidence.append(Evidence(
            system=System.BAZI,
            claim="当前十神位置未见直接食伤信号，不能据此否定养育或子女经历",
            refs=[ids.bz_pillar("hour")],
            polarity=Polarity.NEUTRAL,
            weight=0.6,
            source="子平法·食伤透藏",
        ))
    verdict = (
        "食伤较显，养育、教学或长期创造更容易通过表达、方法和具体产出进入生活"
        if exposed else
        "养育与长期创造较依赖现实阶段触发，应以时柱责任方式和真实经历继续核验"
    )
    return DimensionResult(
        "children", System.BAZI, verdict,
        0.15 if exposed else 0.0, Confidence.MEDIUM, evidence,
    )


def _vedic_children(bundle: ChartBundle) -> DimensionResult:
    """先用 D1 第五宫立案，再由 D9 与 D7 分层验证。"""
    chart = bundle.vedic
    if "houses" not in chart.available_scope:
        return DimensionResult(
            "children", System.VEDIC,
            "出生时间精度不足，第五宫与 D7 判断已关闭",
            0.0, Confidence.LOW, [Evidence(
                System.VEDIC,
                "当前只保留木星的星座位置，不能据此判断第五宫或子女分盘",
                [ids.vd_graha("jupiter")], Polarity.NEUTRAL, 0.5,
                "PROJECT.md·时间精度降级",
            )],
        )

    rao = assess_topic(chart, CHILDREN_TOPIC)
    fifth_lord = str(chart.houses[5]["lord"])
    fifth_lord_house = int(chart.grahas[fifth_lord]["house"])
    evidence = [Evidence(
        System.VEDIC,
        f"D1 第五宫主落第{fifth_lord_house}宫，养育、教学与长期创造连接{_HOUSE_THEMES[fifth_lord_house]}",
        [ids.vd_house(5), ids.vd_graha(fifth_lord), ids.vd_house(fifth_lord_house)],
        Polarity.NEUTRAL, 1.0, "BPHS·D1 第五宫主落宫",
    )]
    occupants = [
        name for name, graha in chart.grahas.items()
        if int(graha["house"]) == 5
    ]
    if occupants:
        evidence.append(Evidence(
            System.VEDIC,
            "D1 第五宫有行星直接参与，创造、教育或养育责任在本命结构中较显性",
            [ids.vd_house(5), *(ids.vd_graha(item) for item in occupants[:3])],
            Polarity.NEUTRAL, 0.9, "BPHS·D1 第五宫行星",
        ))
    putrakaraka = chart.karakas.get("Putrakaraka")
    if putrakaraka is not None:
        evidence.append(Evidence(
            System.VEDIC,
            "Putrakaraka 作为子女与传承主题的辅助指示星",
            [str(putrakaraka["id"])],
            Polarity.NEUTRAL, 0.8, "Jaimini·Putrakaraka",
        ))
    evidence.append(Evidence(
        System.VEDIC,
        "木星作为养育、教育与成长主题的自然指示星，只与 D1 第五宫共同使用",
        [ids.vd_house(5), ids.vd_graha("jupiter")],
        Polarity.NEUTRAL, 0.8, "Parashara 传统·木星与第五宫",
    ))
    evidence.extend(rao.d1.evidence)
    evidence.extend(rao.d1.afflictions)
    evidence.extend(rao.evidence)
    return DimensionResult(
        "children", System.VEDIC,
        (
            f"D1 把养育、教育与长期创造连接到{_HOUSE_THEMES[fifth_lord_house]}；"
            + ("D1 承诺成立" if rao.d1.promise else "D1 承诺门未通过，D7 不参与立案")
            + f"；D9／D7：{signal_text(rao.signal)}"
        ),
        0.0, Confidence.MEDIUM, evidence, rule_trace=rao,
    )


def _reconcile_children(
    bazi: DimensionResult,
    vedic: DimensionResult,
) -> CrossValidation:
    """合并表达／培育方式与第五宫承接场域，不伪装成生育预言。"""
    return CrossValidation(
        dimension="children",
        status=CrossStatus.COMPLEMENT,
        note="八字说明输出与养育方式，D1 第五宫立案，D9 与 D7 只验证和细化已有承诺。",
        bazi=bazi,
        vedic=vedic,
        resolution=(
            "这组信号更适合解释命主如何培育人、知识、作品或下一代，以及责任会落到哪个现实领域；"
            "它不能单独回答是否生育、何时生产或有几个孩子。"
        ),
        conditions=[
            "D7 不得越过 D1 独立创造子女或养育事件",
            "不得断言怀孕、生育能力、子女数量、性别或健康",
        ],
        evidence=[
            Evidence(
                System.BAZI,
                bazi.verdict,
                _decisive_refs(bazi.evidence, ("食伤系统", "时柱")),
                Polarity.NEUTRAL, 0.9, "合参规则·食伤与时柱",
            ),
            Evidence(
                System.VEDIC,
                vedic.verdict,
                _decisive_refs(vedic.evidence, ("D1 第五宫主", "木星")),
                Polarity.NEUTRAL, 1.0, "合参规则·D1 第五宫基础",
            ),
        ],
    )


def _refs_by_ten_gods(shi_shen: dict[str, str], gods: frozenset[str]) -> list[str]:
    """按透干、月令藏干、其他藏干排序食伤位置。"""
    ordered = [
        *(ids.bz_stem(pillar) for pillar in ("month", "hour", "year")),
        *(ids.bz_hidden("month", layer) for layer in ("benqi", "zhongqi", "yuqi")),
        *(ids.bz_hidden(pillar, layer) for pillar in ("hour", "day", "year") for layer in ("benqi", "zhongqi", "yuqi")),
    ]
    return [item for item in ordered if shi_shen.get(item) in gods]


def _decisive_refs(evidence: list[Evidence], markers: tuple[str, ...]) -> list[str]:
    """只返回第一条决定性证据的高亮，避免圈选所有检查位置。"""
    for marker in markers:
        item = next((candidate for candidate in evidence if marker in candidate.claim), None)
        if item is not None:
            return item.refs[:4]
    return evidence[0].refs[:4]
