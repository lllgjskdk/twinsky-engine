"""八字命局结构的可审计入口。

这里只公开排盘层已经固化的格局事实；没有实现的调候用神、喜忌强弱不做猜测。
"""

from __future__ import annotations

from twinsky_engine import ids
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


def analyze_structure(bundle: ChartBundle) -> CrossValidation:
    """返回命局格局、格神、格局派用神、成败与相神的事实层摘要。"""
    bazi = _bazi_result(bundle)
    vedic = _vedic_context(bundle)
    config_audit = _configuration_audit(bundle)
    return CrossValidation(
        dimension="chart_structure",
        status=CrossStatus.COMPLEMENT,
        note=(
            "八字负责命局格局事实；吠陀只提供独立 D1 背景，不替代八字用神裁决。"
            f"{config_audit}"
        ),
        bazi=bazi,
        vedic=vedic,
        resolution=(
            f"{bazi.verdict}。本问题先以八字月令取格、格神与已实现的成败层为主；"
            "调候用神、完整喜忌与旺衰取用若未被规则层明确计算，就保留为未裁决。"
            f"{config_audit}"
        ),
        conditions=[
            "格神、格局派用神与相神是不同层级；相神只表示当前规则识别的护格或救应位置。",
            "未实现的调候、旺衰喜忌不能由吠陀 D1 补算。",
            config_audit,
        ],
        evidence=[
            Evidence(
                System.BAZI,
                bazi.verdict,
                bazi.highlight,
                Polarity.NEUTRAL,
                1.0,
                "子平法·月令取格与成败层",
            ),
            Evidence(
                System.VEDIC,
                vedic.verdict,
                vedic.highlight,
                Polarity.NEUTRAL,
                0.5,
                "吠陀 D1·独立背景，不替代八字格局",
            ),
        ],
    )


def _configuration_audit(bundle: ChartBundle) -> str:
    """核对两套盘的输入与线上固定计算口径，不以现实反馈反推配置。"""
    bazi_birth = bundle.bazi.birth
    vedic_birth = bundle.vedic.birth
    issues: list[str] = []
    if bazi_birth.raw_datetime != vedic_birth.raw_datetime:
        issues.append("两盘原始出生时间不一致")
    if (bazi_birth.lat, bazi_birth.lng, bazi_birth.tz_offset) != (
        vedic_birth.lat, vedic_birth.lng, vedic_birth.tz_offset,
    ):
        issues.append("两盘出生地点或时区偏移不一致")
    if bazi_birth.active_mode.value != "longitude":
        issues.append(f"八字真太阳时模式为 {bazi_birth.active_mode.value}，线上应为 longitude")
    if bundle.bazi.zishi_rule.value != "no_switch":
        issues.append(f"子时换日规则为 {bundle.bazi.zishi_rule.value}，线上应为 no_switch")
    if bazi_birth.t_longitude is None:
        issues.append("八字缺少经度校正时间")
    config = bundle.vedic.calculation_config
    expected = {
        "ayanamsa": "true_citra",
        "house_system": "whole_sign",
        "node_type": "true_node",
        "karaka_scheme": "eight",
        "varga_profile": "jhora8_default_v1",
    }
    for key, value in expected.items():
        actual = config.get(key, bundle.vedic.house_system if key == "house_system" else None)
        if actual != value:
            issues.append(f"吠陀 {key}={actual or '缺失'}，期望 {value}")
    if not config.get("timezone"):
        issues.append("吠陀缺少 IANA 时区")
    if issues:
        return "计算口径审计需复核：" + "；".join(issues) + "。"
    return (
        "计算口径审计通过：两盘使用同一出生输入；八字采用经度校正真太阳时与子时不换日，"
        "吠陀采用 True Citra、整宫制、真交点与固定 IANA 时区。"
    )


def structure_deep_insight(bundle: ChartBundle) -> DeepInsight:
    """把格局事实翻译成用户能区分的“已裁决／未裁决”两层。"""
    chart = bundle.bazi
    refs = _bazi_refs(chart)
    if chart.ge_ju is None:
        candidates = "、".join(item.grid for item in chart.ge_ju_candidates)
        statement = (
            "月令司令已经进入盘面，但当前规则没有完成稳定取格；"
            + (f"目前仅保留{candidates}为候选，" if candidates else "")
            + f"因此本次只能保留“{chart.ge_ju_unavailable_reason or '格局未裁决'}”，"
            "不能把其他维度的描述冒充命格结论。"
        )
        kind = InsightKind.HYPOTHESIS
        confidence = Confidence.LOW
    else:
        status = chart.ge_ju_status or "成败未裁决"
        god = chart.ge_ju_god.ten_god if chart.ge_ju_god is not None else "未固化"
        rescue = (
            chart.xiang_shen.ten_god
            if chart.xiang_shen is not None else
            "确认无相神"
            if chart.xiang_shen_resolution_status.value == "absent" else
            "相神未裁决"
        )
        yong = chart.ge_ju_yong_shen
        yong_text = "格局派用神未裁决"
        if yong is not None:
            categories = "、".join(yong.ten_gods)
            yong_text = f"格局派用神为{categories}"
            if yong.primary is not None:
                yong_text += f"，盘面主用为{yong.primary.stem}（{yong.primary.ten_god}）"
        statement = (
            f"按本版常格规则取{chart.ge_ju}，格神为{god}，成败层为{status}，"
            f"{yong_text}，相神层为{rescue}。这里的用神只按格局派的顺逆取法，"
            "不混入调候用神、旺衰喜忌或其他流派清单。"
        )
        kind = InsightKind.STRUCTURE
        confidence = Confidence.MEDIUM  # 规则闭合不等于实证预测置信度。
    return DeepInsight(
        dimension="destiny_pattern",
        title="命局结构：先分清格名、成败与用神层级",
        statement=statement,
        kind=kind,
        confidence=confidence,
        verification_questions=[
            "你要核对的是格局名称、成败状态，还是调候与喜忌用神？三者不是同一层。",
            "若现实表现与格局描述不符，应先复核出生时间、真太阳时与取格条件，不用其他维度强行覆盖。",
        ],
        advice=[
            "把格神、格局派用神、相神和现实取用分开记录，避免把其中一层直接当成万能喜用。",
        ],
        evidence=[
            Evidence(
                System.BAZI,
                statement,
                refs,
                Polarity.NEUTRAL,
                1.0,
                "子平法·命局结构层级",
            ),
        ],
    )


def _bazi_result(bundle: ChartBundle) -> DimensionResult:
    chart = bundle.bazi
    refs = _bazi_refs(chart)
    if chart.ge_ju is None:
        candidates = "、".join(item.grid for item in chart.ge_ju_candidates)
        verdict = (
            f"月令司令已确定，取格尚未裁决"
            + (f"；候选为{candidates}" if candidates else "")
            + f"：{chart.ge_ju_unavailable_reason or '当前版本未覆盖'}"
        )
        confidence = Confidence.LOW
    else:
        status = chart.ge_ju_status or "成败未裁决"
        god = chart.ge_ju_god.ten_god if chart.ge_ju_god is not None else "未固化"
        yong = chart.ge_ju_yong_shen
        if yong is None:
            yong_text = "格局派用神未裁决"
        else:
            yong_text = f"格局派用神为{'、'.join(yong.ten_gods)}"
            if yong.primary is not None:
                yong_text += f"（主用{yong.primary.stem}·{yong.primary.ten_god}）"
        verdict = f"八字为{chart.ge_ju}；格神为{god}；{yong_text}；成败层为{status}"
        if chart.ge_ju_variant:
            verdict += f"；子型为{chart.ge_ju_variant}"
        confidence = Confidence.HIGH if chart.ge_ju_status is not None else Confidence.MEDIUM
    return DimensionResult(
        "chart_structure", System.BAZI, verdict, 1.0 if chart.ge_ju else 0.0,
        confidence, [Evidence(
            System.BAZI, verdict, refs, Polarity.NEUTRAL, 1.0,
            "子平法·月令取格与成败层",
        )],
    )


def _vedic_context(bundle: ChartBundle) -> DimensionResult:
    chart = bundle.vedic
    refs = [ids.vd_lagna()]
    verdict = "吠陀 D1 仅保留上升与命主背景，不把印度宫位直接改写成八字格局或用神"
    if "houses" in chart.available_scope:
        lord = str(chart.houses[1]["lord"])
        house = int(chart.grahas[lord]["house"])
        refs.extend([ids.vd_house(1), ids.vd_graha(lord), ids.vd_house(house)])
        verdict += f"；命主星落第{house}宫"
    return DimensionResult(
        "chart_structure", System.VEDIC, verdict, 0.0, Confidence.LOW,
        [Evidence(System.VEDIC, verdict, refs, Polarity.NEUTRAL, 0.5,
                  "吠陀 D1·独立背景")],
    )


def _bazi_refs(chart) -> list[str]:
    refs = [ids.bz_hidden("month", "benqi")]
    refs.extend(item.god.id for item in chart.ge_ju_candidates)
    if chart.ge_ju_god is not None:
        refs.append(chart.ge_ju_god.id)
    if chart.xiang_shen is not None:
        refs.append(chart.xiang_shen.id)
    if chart.ge_ju_yong_shen is not None and chart.ge_ju_yong_shen.primary is not None:
        refs.append(chart.ge_ju_yong_shen.primary.id)
    return list(dict.fromkeys(refs))
