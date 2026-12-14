"""把确定性判断翻译成自然、直接且可核验的用户文案。

本模块不产生新判断，只编排调用方已经提供的结论、证据说明和核验问题。
"""

from __future__ import annotations

from datetime import date
import re

from .schema import CandidateJudgment, CandidateRank, Confidence, EventDirection


_POSSIBILITY = {
    Confidence.HIGH: "大概率",
    Confidence.MEDIUM: "更可能",
    Confidence.LOW: "有一定概率",
}

_PUBLIC_TERMS = (
    ("Vargottama Lagna", "D1 与 D9 上升保持同星座"),
    ("Amatyakaraka", "事业执行指示星"),
    ("Atmakaraka", "核心自我指示星"),
    ("Darakaraka", "关系对象指示星"),
    ("Putrakaraka", "子女与传承指示星"),
    ("Matrikaraka", "照料与家庭指示星"),
    ("Baladi Avastha", "生命周期状态"),
    ("Avastha", "辅助状态"),
    ("Shadbala", "行星综合力量"),
    ("BPHS", "吠陀原局"),
    ("dasha", "运期"),
    ("Vargottama", "D1 与分盘保持同星座"),
    ("SAV", "宫位综合支持度"),
)

_HISTORICAL_PERIOD = re.compile(
    r"((?:19|20)\d{2}-\d{2}-\d{2})\s+至\s+((?:19|20)\d{2}-\d{2}-\d{2})\s+前："
)


def historical_candidate_period(statement: str) -> str:
    """返回历史候选的实际日历年；结束日为元旦时不误算下一年。"""
    match = _HISTORICAL_PERIOD.match(statement)
    if match is None:
        return "时间待核验"
    start, end = (date.fromisoformat(item) for item in match.groups())
    last_year = end.year - 1 if (end.month, end.day) == (1, 1) else end.year
    return str(start.year) if last_year <= start.year else f"{start.year}—{last_year}"


def rank_historical_candidates(
    candidates: list[CandidateJudgment], *, positive: bool, limit: int = 3,
) -> list[tuple[int, CandidateJudgment]]:
    """历史问法做相对排序，不再误用重大事件触发门槛。"""
    preferred = {
        EventDirection.EXPANSION: 4,
        EventDirection.CONSOLIDATION: 3,
        EventDirection.UNDETERMINED: 1,
        EventDirection.TRANSITION: 0,
        EventDirection.PRESSURE: -1,
    } if positive else {
        EventDirection.PRESSURE: 4,
        EventDirection.TRANSITION: 3,
        EventDirection.UNDETERMINED: 1,
        EventDirection.CONSOLIDATION: 0,
        EventDirection.EXPANSION: -1,
    }
    confidence = {Confidence.HIGH: 2, Confidence.MEDIUM: 1, Confidence.LOW: 0}
    ranked = sorted(
        (
            (index, item) for index, item in enumerate(candidates)
            if item.kind == "timing" and item.rank is not CandidateRank.REJECTED
        ),
        key=lambda pair: (
            preferred[pair[1].direction],
            pair[1].rank is CandidateRank.PRIMARY,
            confidence[pair[1].confidence],
            len({evidence.system for evidence in pair[1].evidence}),
            sum(evidence.weight for evidence in pair[1].evidence),
        ),
        reverse=True,
    )
    selected: list[tuple[int, CandidateJudgment]] = []
    intervals: list[tuple[date, date]] = []
    periods: set[str] = set()
    for pair in ranked:
        match = _HISTORICAL_PERIOD.match(pair[1].statement)
        interval = (
            tuple(date.fromisoformat(item) for item in match.groups())
            if match is not None else None
        )
        period = historical_candidate_period(pair[1].statement)
        if period in periods or (
            interval is not None
            and any(interval[0] < end and start < interval[1] for start, end in intervals)
        ):
            continue
        periods.add(period)
        if interval is not None:
            intervals.append(interval)
        selected.append(pair)
        if len(selected) == limit:
            break
    return selected


def public_language(text: str) -> str:
    """只翻译公开正文中的专业简称，不改规则对象与 Evidence。"""
    for technical, readable in _PUBLIC_TERMS:
        text = text.replace(technical, readable)
        text = text.replace(f" {readable}", readable).replace(f"{readable} ", readable)
    return text


def user_language(text: str) -> str:
    """把公开章节里的工程术语翻成自然中文，不改候选或规则原文。"""
    text = public_language(text)
    text = re.sub(r"(?<=[\u4e00-\u9fffA-Za-z0-9])\s+运期", "运期", text)
    replacements = (
        (r"D10 盘面已开放，但本条仍只使用已有 D1 事业证据", "事业分盘只作补充，最终仍需用现实职责与成果核验"),
        (r"D24 盘面已开放，但本条仍只使用已有 D1 学习证据", "学习分盘只作补充，最终仍需用现实训练与成果核验"),
        (r"D4 盘面已开放，但本条仍只使用已有 D1 住所证据", "居住与资产分盘只作补充，最终仍需用现实安排核验"),
    )
    for technical, readable in replacements:
        text = re.sub(technical, readable, text)
    text = text.replace("当前精度或规则范围下不可用", "本次没有足够资料提供这一侧的补充")
    text = text.replace("candidate_index", "判断序号")
    text = text.replace("source_id", "资料来源")
    text = text.replace("candidate", "判断")
    text = text.replace("highlight", "依据")
    text = text.replace("ForecastWindow", "时间窗口")
    text = text.replace("CrossValidation", "合参校验")
    text = re.sub(r"\b(?:bz|vd)\.[A-Za-z0-9_.-]+\b", "盘面依据", text)
    text = text.replace("事业分盘 迁移层受损", "事业分盘显示变动与退出压力")
    text = text.replace("事业分盘 未回归前不用分盘扩大结论", "事业分盘只作补充，不单独扩大结论")
    text = text.replace("第十宫主", "事业宫主")
    text = re.sub(
        r"当前无综合力量数据；Baladi年龄状态系数为[^。]+。?",
        "这一层只作辅助判断，现实兑现度仍需结合实际经历核验。",
        text,
    )
    text = re.sub(
        r"十宫主力量比为\s*[0-9.]+，承接力达到基准",
        "事业承接力达到可用基准",
        text,
    )
    # Keep the user-facing copy concrete without exposing internal varga names.
    for technical, readable in (
        ("D16", "移动与舒适分盘"),
        ("D24", "学习分盘"),
        ("D12", "家庭与代际分盘"),
        ("D10", "事业分盘"),
        ("D9", "长期承接盘"),
        ("D7", "子女与传承分盘"),
        ("D4", "居住与资产分盘"),
        ("D2", "财富分盘"),
        ("D1", "本命盘"),
    ):
        text = re.sub(
            rf"(?<![A-Za-z0-9]){re.escape(technical)}(?![A-Za-z0-9])",
            readable,
            text,
        )
    text = re.sub(r"(?<![A-Za-z0-9])D(?:[1-9]|[1-5]\d|60)(?![A-Za-z0-9])", "分盘", text)
    text = text.replace("事业分盘 迁移层受损", "事业分盘显示变动与退出压力")
    text = text.replace("事业分盘 未回归前不用分盘扩大结论", "事业分盘只作补充，不单独扩大结论")
    # 技术简称替换后，去掉中文术语两侧残留的排版空格。
    public_terms = (
        "本命盘", "长期承接盘", "事业分盘", "财富分盘", "居住与资产分盘",
        "家庭与代际分盘", "子女与传承分盘", "学习分盘", "移动与舒适分盘",
    )
    for term in public_terms:
        text = re.sub(rf"{re.escape(term)}\s+(?=[\u4e00-\u9fff])", term, text)
        text = re.sub(rf"(?<=[\u4e00-\u9fff])\s+{re.escape(term)}", term, text)
    return text


def sanitize_ai_response(response: object) -> object:
    """只清洗 AI 面向用户的文本，保留候选索引、证据和评分字段不变。"""
    if not isinstance(response, dict) or not isinstance(response.get("claims"), list):
        return response
    claims = []
    for claim in response["claims"]:
        if not isinstance(claim, dict) or not isinstance(claim.get("text"), str):
            claims.append(claim)
            continue
        normalized = dict(claim)
        normalized["text"] = user_language(claim["text"])
        claims.append(normalized)
    normalized_response = dict(response)
    normalized_response["claims"] = claims
    if all(isinstance(claim, dict) and isinstance(claim.get("text"), str) for claim in claims):
        normalized_response["answer"] = "\n".join(claim["text"].strip() for claim in claims)
    return normalized_response


def possibility_phrase(confidence: Confidence) -> str:
    """将内部置信度翻译成用户可读的可能性，不显示评分标签。"""
    return _POSSIBILITY[confidence]


def candidate_lead(statement: str) -> str:
    """从候选原文挑出一条结论句，绝不改写或新增事实。

    候选正文仍保留在推理包与完整报告；首屏只需要先让用户看到判断落点。
    规则作者通常把收束放在句尾，因此按固定优先级从后向前取句，避免依赖
    模型摘要或自由改写。
    """
    sentences = [
        item.strip()
        for item in re.split(r"(?<=[。！？])", statement)
        if item.strip()
    ]
    if not sentences:
        return statement.strip()
    for marker in ("现阶段", "因此", "主要瓶颈", "核心", "关键", "应先", "不宜"):
        for sentence in reversed(sentences):
            if marker in sentence:
                return sentence
    return sentences[-1]


def direct_lead(label: str, statement: str, confidence: Confidence) -> str:
    """用问题维度、可能性与既有主判断生成开门见山的第一句。"""
    return public_language(
        f"先说结论：{label}，{possibility_phrase(confidence)}呈现为——{statement}"
    )


def system_reading(bazi: str, vedic: str) -> str:
    """分别保留两套体系的职责，避免把盘面依据揉成一团。"""
    return public_language(f"八字：先立骨架——{bazi}\n吠陀：再看这件事如何承接——{vedic}")


def resolved_reading(
    *,
    label: str,
    resolution: str,
    note: str,
    bazi: str,
    vedic: str,
    confidence: Confidence,
) -> str:
    """将合参裁决写成结论、两盘依据与张力解释三层。"""
    parts = [
        direct_lead(label, resolution, confidence),
        "为什么这么判断：",
        system_reading(bazi, vedic),
    ]
    if note.strip() and note.strip() != resolution.strip():
        parts.append(f"真正的张力在于：{note}")
    parts.append(f"说得直白一点：{_first_clause(resolution)}")
    return public_language("\n".join(parts))


def grounded_insight(statement: str, questions: list[str]) -> str:
    """把深层结论落到已有核验问题，禁止模板自行虚构生活场景。"""
    statement = _number_hidden_layers(statement)
    if not questions:
        return public_language(statement)
    return public_language(f"{statement}\n\n落到现实里，先核验这一点：{questions[0]}")


def _number_hidden_layers(statement: str) -> str:
    """只给既有的隐性模式六层编号，提升长文阅读节奏。"""
    labels = (
        "表面给人的印象：",
        "私下真正被什么驱动：",
        "关系中的隐藏需求与测试：",
        "压力下的防御和恢复方式：",
        "欲望、审美与信息偏好：",
        "核验与反例：",
    )
    result = statement
    for index, label in enumerate(labels, start=1):
        result = result.replace(label, f"{index}. {label}")
    return result


def _first_clause(text: str) -> str:
    """只压缩已有结论的第一句，不另造总结。"""
    normalized = " ".join(text.split())
    for marker in ("。", "；"):
        if marker in normalized:
            return f"{normalized.split(marker, 1)[0]}{marker}"
    return normalized
