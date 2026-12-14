"""合盘工作台里的 36 分合婚卡片：只列总分与八项分数，不给传统分档结论。

中文标签带 data-i18n，由页面按所选语言替换；星宿名保持梵文转写，与吠陀盘一致。
"""

from __future__ import annotations

import json
from html import escape
from typing import Any

from .ashtakoota import GANA_ZH, LORD_ZH, NADI_ZH, RASI_ZH, VARNA_ZH, VASHYA_ZH, YONI_ORDER, YONI_ZH, _bhakoot_distance


KUTA_GLOSS = {
    "varna": "品级", "vashya": "相互吸引", "tara": "星宿吉数", "yoni": "本性",
    "graha_maitri": "主星友谊", "gana": "气质", "bhakoot": "月亮星座距离", "nadi": "脉性",
}
# Each kuta compares one classification of the two Moons.
_FIELD = {"varna": "varna", "vashya": "vashya", "tara": "nakshatra_name", "yoni": "yoni",
          "graha_maitri": "lord", "gana": "gana", "bhakoot": "rasi", "nadi": "nadi"}
_LABELS = {"varna": VARNA_ZH, "vashya": VASHYA_ZH, "yoni": YONI_ZH, "graha_maitri": LORD_ZH,
           "gana": {key: f"{value}型" for key, value in GANA_ZH.items()}, "bhakoot": RASI_ZH,
           "nadi": {key: value.split()[0] for key, value in NADI_ZH.items()}}


def _t(text: str, values: dict[str, Any] | None = None) -> str:
    shown = text
    for name, value in (values or {}).items():
        shown = shown.replace(f"{{{name}}}", str(value))
    extra = f" data-i18n-values='{escape(json.dumps(values, ensure_ascii=False), quote=True)}'" if values else ""
    return f'<span data-i18n="{escape(text)}"{extra}>{escape(shown)}</span>'


def _number(value: float) -> str:
    return f"{value:g}"


def _range(low: float, high: float) -> str:
    return _number(low) if low == high else f"{_number(low)}–{_number(high)}"


def _category(kuta: str, value: str) -> str:
    labels = _LABELS.get(kuta)
    return _t(labels[value]) if labels else escape(value)


def _side(kuta: str, segments: list[dict[str, Any]]) -> str:
    values = list(dict.fromkeys(segment[_FIELD[kuta]] for segment in segments))
    return " / ".join(_category(kuta, value) for value in values)


def _detail(kuta: str, groom: list[dict[str, Any]], bride: list[dict[str, Any]]) -> str:
    text = f"{_side(kuta, groom)} · {_side(kuta, bride)}"
    if kuta == "bhakoot" and len(groom) == len(bride) == 1:
        text += f'<br>{_t("相距 {distance}", {"distance": _bhakoot_distance(groom[0], bride[0])})}'
    return text


def _moon_line(segments: list[dict[str, Any]]) -> str:
    if segments[0]["start"] is None:
        moon = segments[0]
        return (f'{_t(RASI_ZH[moon["rasi"]])} · {escape(moon["nakshatra_name"])} · '
                f'{_t("第 {pada} 足", {"pada": moon["pada"]})}')
    rows = "".join(
        f'<li>{_t("当天 {start}–{end}", {"start": item["start"], "end": item["end"]})}'
        f'<span>{_t(RASI_ZH[item["rasi"]])} · {escape(item["nakshatra_name"])}</span></li>'
        for item in segments)
    return f'{_t("出生时间不确定")}<ul class="koota-moon-segments">{rows}</ul>'


def render_ashtakoota_card(result: dict[str, Any], names: dict[str, str]) -> str:
    """names: 双方在页面上的称呼（current／secondary）。"""
    moons = result["moons"]
    single = not result["same_sex"]
    role = {}
    if single:
        direction = result["directions"][0]
        role = {direction["groom"]: "男方", direction["bride"]: "女方"}
    people = "".join(
        f'<div><dt>{escape(names[scope])}{f" · {_t(role[scope])}" if scope in role else ""}</dt>'
        f'<dd>{_moon_line(moons[scope])}</dd></div>'
        for scope in ("current", "secondary"))
    blocks = []
    for direction in result["directions"]:
        groom, bride = direction["groom"], direction["bride"]
        rows = "".join(
            f'<tr data-kuta="{kuta["key"]}"><th scope="row"><b>{escape(kuta["name"])}</b>{_t(KUTA_GLOSS[kuta["key"]])}</th>'
            f'<td class="koota-detail">{_detail(kuta["key"], moons[groom], moons[bride])}</td>'
            f'<td class="koota-score"><span class="koota-meter" aria-hidden="true"><i style="width:{kuta["high"] / kuta["max"] * 100:.1f}%"></i></span>'
            f'<b>{_range(kuta["low"], kuta["high"])}</b><small>/{kuta["max"]}</small></td></tr>'
            for kuta in direction["kutas"])
        heading = "" if single else (
            f'<h4>{_t("以 {groom} 为男方、{bride} 为女方", {"groom": names[groom], "bride": names[bride]})}</h4>')
        blocks.append(
            f'<section class="koota-direction">{heading}'
            f'<p class="koota-total"><span>{_t("总分")}</span><strong>{_range(direction["low"], direction["high"])}</strong>'
            f'<small>/ {direction["max"]}</small></p>'
            f'<table class="koota-rows"><thead><tr><th scope="col">{_t("项目")}</th>'
            f'<th scope="col">{_t("男方")} · {_t("女方")}</th><th scope="col">{_t("分数")}</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></section>')
    notes = [_t("同性双方按两个方向各算一次。")] if not single else []
    if result["time_uncertain"]:
        notes.append(_t("出生时间不确定时，分数按当天月亮可能所在的位置给出范围。"))
    notes.append(_t("按 AstroSage Guna Milan 算法比较双方本命月亮。"))
    return (
        '<article class="koota-card" data-ashtakoota>'
        f'<header><h3>{_t("36 分合婚")}</h3><p>Ashtakoota</p></header>'
        f'<dl class="koota-people">{people}</dl>'
        f'{"".join(blocks)}'
        f'<footer>{"".join(f"<p>{note}</p>" for note in notes)}</footer>'
        '</article>'
    )


def animal_catalog() -> list[dict[str, str]]:
    """The 14 Yoni animals in classical order, for the gallery on the 36 分合婚 page."""
    return [{"key": key, "label": YONI_ZH[key]} for key in YONI_ORDER]


def animal_people(result: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    """每人的本性动物（Yoni，按本命月亮所在星宿）；出生时间不确定时可能有两种。"""
    return {
        scope: {"name": names[scope],
                "animals": [{"key": yoni, "label": YONI_ZH[yoni]}
                            for yoni in dict.fromkeys(segment["yoni"] for segment in result["moons"][scope])],
                "rasi": list(dict.fromkeys(segment["rasi"] for segment in result["moons"][scope])),
                "stars": list(dict.fromkeys(segment["nakshatra_name"] for segment in result["moons"][scope]))}
        for scope in ("current", "secondary")
    }


def score_totals(result: dict[str, Any], names: dict[str, str]) -> list[dict[str, Any]]:
    """The total for the reveal: one for a man and a woman, one per direction for a same-sex pair."""
    return [{"groom": names[direction["groom"]] if result["same_sex"] else None,
             "text": _range(direction["low"], direction["high"]), "max": direction["max"]}
            for direction in result["directions"]]
