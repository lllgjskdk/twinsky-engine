"""按需提供双向八字关系；只计算对应，不替 LLM 决定关系结论。"""
from dataclasses import replace

from . import bazi, constants, ids
from .precision import allows_fact, birth_precision
from .schema import PairEvidence, System

BAZI_PAIR_LAYERS = frozenset({"branches", "day_masters", "stems", "ten_gods", "timing", "shen_sha"})
PILLAR_LABELS = dict(zip(ids.PILLARS, "年月日时"))
HIDDEN_LABELS = dict(zip(ids.HIDDEN_LAYERS, ("本气", "中气", "余气")))
# 年支、日支各自查表，不混同为对方本命神煞；完整查表与适用范围见 PAIR_CHAT_TOOLS.md。
SHEN_SHA = (
    ("桃花", "taohua", dict(zip(("申子辰", "寅午戌", "巳酉丑", "亥卯未"), "酉卯午子"))),
    ("驿马", "yima", dict(zip(("申子辰", "寅午戌", "巳酉丑", "亥卯未"), "寅申亥巳"))),
    ("华盖", "huagai", dict(zip(("申子辰", "寅午戌", "巳酉丑", "亥卯未"), "辰戌丑未"))),
)


def _pillars(chart):
    return [p for p in ids.PILLARS if p != "hour" or allows_fact(birth_precision(chart.birth), "hour_pillar")]


def _fact(key, claim, refs, *, category="synastry", source="天干阴阳五行、五合及日主十神对应 v1"):
    return PairEvidence(System.BAZI, "pair", claim, refs, source=source, fact_key=key, category=category)


def _stem_relation(left, right):
    le, _ = bazi.STEM_PROPERTIES[left]
    re, _ = bazi.STEM_PROPERTIES[right]
    if le == re:
        relation = "同五行"
    elif bazi.PRODUCES[le] == re:
        relation = f"{left}生{right}"
    elif bazi.PRODUCES[re] == le:
        relation = f"{right}生{left}"
    elif bazi.CONTROLS[le] == re:
        relation = f"{left}克{right}"
    else:
        relation = f"{right}克{left}"
    if frozenset({left, right}) in bazi.STEM_COMBINATIONS:
        relation += "、天干五合（未判合化）"
    return relation


def expanded_bazi_facts(pair, layers, year_range=None):
    result = []
    a, b = pair.a.bazi, pair.b.bazi
    if "day_masters" in layers:
        result.append(_fact("day_masters.v1",
            f"A方日干{a.day_master}与B方日干{b.day_master}：{_stem_relation(a.day_master, b.day_master)}；"
            f"以A方日主看B方日干为{bazi.ten_god(a.day_master, b.day_master)}，"
            f"以B方日主看A方日干为{bazi.ten_god(b.day_master, a.day_master)}。",
            {"A": (ids.bz_stem("day"),), "B": (ids.bz_stem("day"),)}))
    if "stems" in layers:
        for left in _pillars(a):
            for right in _pillars(b):
                if left == right == "day" and "day_masters" in layers:
                    continue
                result.append(_fact(f"stems.{left}.{right}.v1",
                    f"A方{PILLAR_LABELS[left]}干{a.stems[left]}与B方{PILLAR_LABELS[right]}干{b.stems[right]}："
                    f"{_stem_relation(a.stems[left], b.stems[right])}。",
                    {"A": (ids.bz_stem(left),), "B": (ids.bz_stem(right),)}))
    for subject, source, other, target in (("A", a, "B", b), ("B", b, "A", a)):
        if "ten_gods" in layers:
            for pillar in _pillars(target):
                stem = target.stems[pillar]
                parts = [f"天干{stem}为{bazi.ten_god(source.day_master, stem)}"]
                refs = [ids.bz_stem(pillar)]
                for layer, hidden in target.hidden_stems[pillar].items():
                    if hidden:
                        parts.append(f"藏干{HIDDEN_LABELS[layer]}{hidden}为{bazi.ten_god(source.day_master, hidden)}")
                        refs.append(ids.bz_hidden(pillar, layer))
                result.append(_fact(f"ten_gods.{subject}.{pillar}.v1",
                    f"以{subject}方日主{source.day_master}为参照，{other}方{PILLAR_LABELS[pillar]}柱："
                    + "、".join(parts) + "。这是跨盘对应，非对方自己的十神。",
                    {subject: (ids.bz_stem("day"),), other: tuple(refs)}))
        if "shen_sha" in layers:
            for basis in ("year", "day"):
                branch = source.branches[basis]
                for name, key, table in SHEN_SHA:
                    expected = next(value for group, value in table.items() if branch in group)
                    matches = [p for p in _pillars(target) if target.branches[p] == expected]
                    # Return the lookup even if unmatched: absence is not silently treated as a favourable result.
                    positions = "、".join(f"{PILLAR_LABELS[p]}支" for p in matches)
                    result.append(_fact(f"shen_sha.{key}.{subject}.{basis}.v1",
                        f"以{subject}方{PILLAR_LABELS[basis]}支{branch}查{name}，对应支为{expected}；"
                        + (f"{other}方{positions}见{expected}" if matches else f"{other}方可用地支未见{expected}")
                        + "。仅作跨盘辅助对应，不改判双方本命神煞。",
                        {subject: (ids.bz_branch(basis),), other: tuple(ids.bz_branch(p) for p in (matches or _pillars(target)))},
                        source="年支/日支三合局神煞查表 v1（桃花、驿马、华盖；仅辅助）"))
    if "timing" in layers:
        if year_range is None:
            raise ValueError("timing 层需要 start_year 与 end_year")
        result.extend(_timing_facts(pair, *year_range))
    elif year_range is not None:
        raise ValueError("年份参数仅用于 timing 层")
    return result


def _pillar_contacts(stem, branch, chart):
    """压缩重复背景，只列天干五合和地支合冲害，五行/十神另列。"""
    contacts = []
    refs = []
    for p in _pillars(chart):
        if frozenset({stem, chart.stems[p]}) in bazi.STEM_COMBINATIONS:
            contacts.append(f"与{PILLAR_LABELS[p]}干{chart.stems[p]}五合（未判合化）")
            refs.append(ids.bz_stem(p))
        relation = constants.branch_relation(branch, chart.branches[p])
        if relation:
            contacts.append(f"与{PILLAR_LABELS[p]}支{chart.branches[p]}{relation}")
            refs.append(ids.bz_branch(p))
    return "、".join(contacts) or "未命中本工具的五合/六合/六冲/六害", refs


def _timing_facts(pair, start_year, end_year):
    # calculate_liu_nian assigns its list; a shallow chart copy keeps the shared natal bundle intact.
    years = bazi.calculate_liu_nian(replace(pair.a.bazi), start_year, end_year)
    result = []
    for year in years:
        parts = [f"{year.year}流年{year.pillar}（按立春换年）；以下为各自排盘口径的运期起止，区间含起点、不含终点。"]
        refs = {"A": [year.id, ids.bz_stem("day")], "B": [year.id, ids.bz_stem("day")]}
        active = {}
        for subject, chart, other, target in (("A", pair.a.bazi, "B", pair.b.bazi), ("B", pair.b.bazi, "A", pair.a.bazi)):
            starts = bazi._lichun_at(year.year, bazi._term_shift_minutes(chart.birth))
            ends = bazi._lichun_at(year.year + 1, bazi._term_shift_minutes(chart.birth))
            contacts, natal_refs = _pillar_contacts(year.stem, year.branch, chart)
            refs[subject].extend(natal_refs)
            parts.append(f"{subject}方：此流年天干为{bazi.ten_god(chart.day_master, year.stem)}，"
                         f"地支藏干十神为{'、'.join(bazi._branch_ten_gods(chart.day_master, year.branch))}；"
                         f"{year.pillar}流年对{subject}方本命：{contacts}。")
            active[subject] = [p for p in chart.da_yun if p.start_date < ends and p.end_date > starts]
            for period in active[subject]:
                refs[subject].append(period.id)
                contacts, target_refs = _pillar_contacts(period.stem, period.branch, target)
                refs[other].extend(target_refs)
                relation = constants.branch_relation(year.branch, period.branch)
                parts.append(f"{subject}方{period.pillar}大运 [{period.start_date.isoformat()}, {period.end_date.isoformat()})，"
                             f"自身天干十神{period.stem_ten_god}；与流年天干{_stem_relation(period.stem, year.stem)}"
                             + (f"、地支{relation}" if relation else "")
                             + f"；{subject}方{period.pillar}大运天干对{other}方日主为{bazi.ten_god(target.day_master, period.stem)}。"
                             + f"{subject}方{period.pillar}大运对{other}方本命：{contacts}。")
            if not active[subject]:
                parts.append(f"{subject}方此年未有已排大运覆盖，不能当作无运势影响。")
        # Describe period pairs only when their intervals overlap; avoid making a transition year one uniform period.
        for left in active["A"]:
            for right in active["B"]:
                if max(left.start_date, right.start_date) >= min(left.end_date, right.end_date):
                    continue
                relation = constants.branch_relation(left.branch, right.branch)
                parts.append(f"上述A方{left.pillar}与B方{right.pillar}大运在各自排盘日期有交叠："
                             f"天干{_stem_relation(left.stem, right.stem)}"
                             + (f"、地支{relation}" if relation else "") + "。")
        result.append(_fact(f"timing.annual.{year.year}.v1", "".join(parts),
                            {s: tuple(dict.fromkeys(r)) for s, r in refs.items()}, category="timing",
                            source="本地立春流年、已排大运起止及双向干支对应 v1"))
    return result
