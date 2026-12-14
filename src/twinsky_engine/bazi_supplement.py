"""已确定四柱的本命查表补充；不重排出生时间，也不裁定吉凶。"""

from lunar_python import EightChar
from lunar_python.util import LunarUtil

from twinsky_engine import ids
from twinsky_engine.bazi import LU_TABLE, REN_TABLE
from twinsky_engine.precision import BirthPrecision, birth_precision


RULE_VERSION = "bazi-supplement-20261020-v2"
_STEMS = "甲乙丙丁戊己庚辛壬癸"
_BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
_GROUPS = ("申子辰", "寅午戌", "巳酉丑", "亥卯未")
_BASIS_LABELS = {"year_branch": "年支", "day_branch": "日支", "year_stem": "年干",
                 "day_stem": "日干", "month_branch": "月支",
                 "year_nayin": "年柱纳音", "day_nayin": "日柱纳音"}
# lunar-python EightChar 的同一长生起点：阳顺阴逆，戊随丙、己随丁。
_CHANGSHENG_START = dict(zip(_STEMS, "亥午寅酉寅酉巳子申卯"))


def _group_table(targets):
    return {branch: target for group, target in zip(_GROUPS, targets) for branch in group}


# 每项：键、名称、独立基准、目标类型、查表。完整出处、异说及表见 docs/BAZI_SUPPLEMENT.md。
_RULES = (
    ("taohua", "桃花", ("year_branch", "day_branch"), "branch", _group_table("酉卯午子")),
    ("yima", "驿马", ("year_branch", "day_branch"), "branch", _group_table("寅申亥巳")),
    ("huagai", "华盖", ("year_branch", "day_branch"), "branch", _group_table("辰戌丑未")),
    ("jiangxing", "将星", ("year_branch", "day_branch"), "branch", _group_table("子午酉卯")),
    # 天乙采用甲戊庚丑未、六辛寅午式；不判昼夜贵，也不混入庚辛同寅午异说。
    ("tianyi", "天乙贵人", ("year_stem", "day_stem"), "branch",
     dict(zip(_STEMS, ("丑未", "子申", "酉亥", "酉亥", "丑未", "子申", "丑未", "寅午", "卯巳", "卯巳")))),
    ("wenchang", "文昌贵人", ("year_stem", "day_stem"), "branch", dict(zip(_STEMS, "巳午申酉申酉亥子寅卯"))),
    ("guoyin", "国印贵人", ("year_stem", "day_stem"), "branch", dict(zip(_STEMS, "戌亥丑寅丑寅辰巳未申"))),
    ("taiji", "太极贵人", ("year_stem", "day_stem"), "branch",
     dict(zip(_STEMS, ("子午", "子午", "卯酉", "卯酉", "辰戌丑未", "辰戌丑未", "寅亥", "寅亥", "巳申", "巳申")))),
    ("lushen", "禄神", ("day_stem",), "branch", LU_TABLE),
    ("yangren", "阳刃", ("day_stem",), "branch", REN_TABLE),
    # 天德有天干及地支两类目标；不把巽/乾/坤/艮当作额外天干。
    ("tiande", "天德贵人", ("month_branch",), "mixed", dict(zip("寅卯辰巳午未申酉戌亥子丑", "丁申壬辛亥甲癸寅丙乙巳庚"))),
    ("yuede", "月德贵人", ("month_branch",), "stem", _group_table("壬丙庚甲")),
    ("hongluan", "红鸾", ("year_branch",), "branch", dict(zip(_BRANCHES, "卯寅丑子亥戌酉申未午巳辰"))),
    ("tianxi", "天喜", ("year_branch",), "branch", dict(zip(_BRANCHES, "酉申未午巳辰卯寅丑子亥戌"))),
    # Supplement rules, version 2.
    ("jiesha", "劫煞", ("year_branch", "day_branch"), "branch", _group_table("巳亥寅申")),
    ("wangshen", "亡神", ("year_branch", "day_branch"), "branch", _group_table("亥巳申寅")),
    ("guchen", "孤辰", ("year_branch",), "branch", dict(zip(_BRANCHES, "寅寅巳巳巳申申申亥亥亥寅"))),
    ("guasu", "寡宿", ("year_branch",), "branch", dict(zip(_BRANCHES, "戌戌丑丑丑辰辰辰未未未戌"))),
    # 年支前后各三位都标勾绞，不分阳男阴女。
    ("goujiao", "勾绞", ("year_branch",), "branch",
     {b: _BRANCHES[(i + 3) % 12] + _BRANCHES[(i - 3) % 12] for i, b in enumerate(_BRANCHES)}),
    ("liue", "六厄", ("year_branch", "day_branch"), "branch", _group_table("卯酉子午")),
    # 纳音五行的长生/临官；水土同申、亥。
    ("xuetang", "学堂", ("year_nayin", "day_nayin"), "branch", dict(zip("金木水火土", "巳亥申寅申"))),
    ("ciguan", "词馆", ("year_nayin", "day_nayin"), "branch", dict(zip("金木水火土", "申寅亥巳亥"))),
    # 通行 App 查法（戌亥互见、辰巳互见），不是《三命通会》按纳音的原法。
    ("tianluo", "天罗", ("year_branch", "day_branch"), "branch", {"戌": "亥", "亥": "戌"}),
    ("diwang", "地网", ("year_branch", "day_branch"), "branch", {"辰": "巳", "巳": "辰"}),
    # 《三命通会》总论诸神煞版，按日干。
    ("hongyan", "红艳", ("day_stem",), "branch", dict(zip(_STEMS, "午午寅未子辰戌酉巳申"))),
)


def has_exact_bazi_time(chart) -> bool:
    """只接受明确到分钟/秒的时间；旧 unknown/period 与 DATE/TIME_RANGE 均降级。"""
    try:
        return birth_precision(chart.birth) in {BirthPrecision.MINUTE, BirthPrecision.SECOND}
    except (AttributeError, ValueError):
        return False


def bazi_supplement(chart) -> dict:
    """从 chart.pillars 派生逐柱纳音、日干长生、日旬空与本命神煞。"""
    result = {"status": "time_unconfirmed", "rule_version": RULE_VERSION, "pillars": {}}
    if not has_exact_bazi_time(chart):
        return result
    pillars = chart.pillars
    if any(pillars.get(name) not in LunarUtil.NAYIN for name in ids.PILLARS):
        raise ValueError("八字补充需要完整、有效的四柱干支")
    day_stem = pillars["day"][0]
    direction = 1 if _STEMS.index(day_stem) % 2 == 0 else -1
    start = _BRANCHES.index(_CHANGSHENG_START[day_stem])
    empty = LunarUtil.getXunKong(pillars["day"])
    for pillar in ids.PILLARS:
        value = pillars[pillar]
        hits = {}
        for key, name, bases, target_kind, table in _RULES:
            for basis in bases:
                anchor_pillar, anchor_kind = basis.split("_")
                anchor = (LunarUtil.NAYIN[pillars[anchor_pillar]][-1] if anchor_kind == "nayin"
                          else pillars[anchor_pillar][0 if anchor_kind == "stem" else 1])
                targets = table.get(anchor, "")
                kind = "stem" if target_kind == "mixed" and targets in _STEMS else target_kind
                kind = "branch" if kind == "mixed" else kind
                target = value[0 if kind == "stem" else 1]
                if target not in targets:
                    continue
                hit = hits.setdefault(key, {"key": key, "name": name, "bases": [], "refs": []})
                hit["bases"].append({
                    "basis": basis, "anchor": anchor, "target": target,
                    "rule_id": f"{RULE_VERSION}.{key}.{basis}",
                    "explanation": f"以{_BASIS_LABELS[basis]}{anchor}查{name}，本柱{'干' if kind == 'stem' else '支'}见{target}；仅记查表对应。",
                })
                hit["refs"].extend((getattr(ids, "bz_pillar" if anchor_kind == "nayin" else f"bz_{anchor_kind}")(anchor_pillar),
                                     getattr(ids, f"bz_{kind}")(pillar)))
        for hit in hits.values():
            hit["refs"] = list(dict.fromkeys(hit["refs"]))
        result["pillars"][pillar] = {
            "nayin": LunarUtil.NAYIN[value],
            "changsheng": EightChar.CHANG_SHENG[(_BRANCHES.index(value[1]) - start) * direction % 12],
            "xunkong": value[1] in empty,
            "shensha": list(hits.values()),
        }
    result["status"] = "calculated"
    return result
