"""The JHora panel under the D1 chart: the birth panchanga, the D1 arudhas, the eleven other
dashas, the pindas and vaiseshikamsa, as JHora 8 prints them at its defaults (twinsky_engine/jhora).

Server-rendered and folded by default (a native <details>), so it needs no script. Each dasha
lists its mahadashas and the antardashas of the one in force on ``as_of``; JHora's own names
(Sanskrit transliterations) are kept so a reader can compare them with JHora line by line.
"""
from __future__ import annotations

from datetime import date, datetime
from html import escape
import json

from .jhora import DASHA_KIND, DASHA_SYSTEMS, jhora_systems
from .jhora.arudha import NAMES as ARUDHA_NAMES

RASIS = ("aries", "taurus", "gemini", "cancer", "leo", "virgo", "libra", "scorpio", "sagittarius",
         "capricorn", "aquarius", "pisces")
RASI_ZH = ("白羊座", "金牛座", "双子座", "巨蟹座", "狮子座", "处女座", "天秤座", "天蝎座", "射手座", "摩羯座",
           "水瓶座", "双鱼座")
GRAHA_ZH = {"sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星", "jupiter": "木星", "venus": "金星",
            "saturn": "土星", "rahu": "罗睺", "ketu": "计都"}
WEEKDAY_ZH = {"Sunday": "星期日", "Monday": "星期一", "Tuesday": "星期二", "Wednesday": "星期三",
              "Thursday": "星期四", "Friday": "星期五", "Saturday": "星期六"}
# JHora's names, with what each runs through.
DASHA_NAMES = {
    "ashtottari": "Ashtottari", "tribhagi": "Tribhagi", "yogini": "Yogini", "kalachakra": "Kalachakra",
    "narayana": "Narayana", "lagna_kendradi": "Lagna Kendradi", "shoola": "Shoola", "niryana_shoola": "Niryana Shoola",
    "drig": "Drig", "sudasa": "Sudasa", "moola": "Moola",
}
DASHA_KIND_ZH = {"graha": "行星运", "sign": "星座运"}
PINDA_ROWS = ("lagna", "sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")
CHEVRON = '<svg class="jhora-chevron" aria-hidden="true" viewBox="0 0 12 12"><path d="m3 4.5 3 3 3-3"/></svg>'


def _t(text: str, values: dict | None = None, tag: str = "span", cls: str = "") -> str:
    """A label the page's i18n runtime can swap (static/i18n.js); ``text`` is the Chinese key."""
    shown = text
    for name, value in (values or {}).items():
        shown = shown.replace("{" + name + "}", str(value))
    attributes = f' class="{cls}"' if cls else ""
    attributes += f' data-i18n="{escape(text)}"'
    if values:
        attributes += f" data-i18n-values='{escape(json.dumps(values, ensure_ascii=False), quote=False)}'"
    return f"<{tag}{attributes}>{escape(shown)}</{tag}>"


def _day(moment: datetime) -> str:
    return moment.strftime("%Y.%m.%d")


def _lord(name: str, period: dict) -> str:
    lord = str(period["lord"])
    label = RASI_ZH[RASIS.index(lord)] if DASHA_KIND[name] == "sign" else GRAHA_ZH[lord]
    extra = f'<small class="jhora-yogini">{escape(period["name"])}</small>' if period.get("name") else ""
    return _t(label, tag="b") + extra


def _tense(period: dict, moment: datetime) -> str:
    return "current" if period["start"] <= moment < period["end"] else "past" if period["end"] <= moment else "future"


def _period_rows(name: str, periods: list, moment: datetime) -> str:
    rows = []
    for period in periods:
        tense = _tense(period, moment)
        current = ' aria-current="true"' if tense == "current" else ""
        rows.append(
            f'<li class="jhora-period {tense}"{current}>'
            f'{_lord(name, period)}<time>{_day(period["start"])}</time>'
            f'<span class="jhora-dash">—</span><time>{_day(period["end"])}</time></li>'
        )
    return "".join(rows)


def _dasha_section(name: str, periods: list, moment: datetime, kalachakra: dict | None) -> str:
    current = next((period for period in periods if period["start"] <= moment < period["end"]), None)
    sub = next((period for period in (current or {}).get("subperiods", []) if period["start"] <= moment < period["end"]), None)
    now = ""
    if current is not None:
        now = f'<span class="jhora-dasha-now">{_lord(name, current)}' + (
            f'<span class="jhora-dash">·</span>{_lord(name, sub)}' if sub is not None else "") + "</span>"
    meta = ""
    if name == "kalachakra" and kalachakra:
        meta = (f'<p class="jhora-note">{"Savya" if kalachakra["savya"] else "Apasavya"} · Paramayush '
                f'{kalachakra["paramayush"]} · Deha {_t(RASI_ZH[kalachakra["deha"]])} · Jiva {_t(RASI_ZH[kalachakra["jiva"]])}</p>')
    body = f'<ol class="jhora-periods">{_period_rows(name, periods, moment)}</ol>'
    if current is not None and current.get("subperiods"):
        lord = RASI_ZH[RASIS.index(current["lord"])] if DASHA_KIND[name] == "sign" else GRAHA_ZH[current["lord"]]
        title = _t("{planet}大运的二级运", {"planet": lord}, tag="h5")
        body += f'{title}<ol class="jhora-periods sub">{_period_rows(name, current["subperiods"], moment)}</ol>'
    return (
        f'<details class="jhora-dasha" data-jhora-dasha="{name}">'
        f'<summary><strong>{escape(DASHA_NAMES[name])}</strong>{_t(DASHA_KIND_ZH[DASHA_KIND[name]], tag="small")}'
        f'{now}{CHEVRON}</summary>{meta}{body}</details>'
    )


def _panchanga_section(panchanga: dict) -> str:
    tithi, nakshatra = panchanga["tithi"], panchanga["nakshatra"]
    left = lambda value: _t("剩余 {percent}", {"percent": f"{value:.2f}%"}, tag="small")  # noqa: E731
    rows = (
        ("年", escape(panchanga["samvatsara"])),
        ("月", escape(panchanga["lunar_month"])),
        ("太阴日", escape(" ".join(part for part in (panchanga["paksha"], tithi["name"]) if part)) + left(tithi["left_percent"])),
        ("月宿", escape(nakshatra["name"]) + left(nakshatra["left_percent"])),
        ("星期", _t(WEEKDAY_ZH[panchanga["weekday"]])),
        ("Yoga", escape(panchanga["yoga"])),
        ("Karana", escape(panchanga["karana"])),
        ("Hora", _t(GRAHA_ZH[panchanga["hora_lord"]])),
    )
    cells = "".join(f'<div><dt>{_t(label) if not label.isascii() else escape(label)}</dt><dd>{value}</dd></div>'
                    for label, value in rows)
    return f'<section class="jhora-section">{_t("出生五支历", tag="h4")}<dl class="jhora-grid">{cells}</dl></section>'


def _arudha_section(arudhas: dict, lagna: int) -> str:
    items = "".join(
        f'<li><b>{name}</b>{_t(RASI_ZH[arudhas[name]])}'
        f'{_t("第{house}宫", {"house": (arudhas[name] - lagna) % 12 + 1}, tag="small")}</li>'
        for name in ARUDHA_NAMES
    )
    return (f'<section class="jhora-section"><h4>Arudha · D1</h4><ul class="jhora-arudhas">{items}</ul>'
            f'{_t("各分盘的 Arudha 标在该分盘格内星座名下方。", tag="p", cls="jhora-note")}</section>')


def _pinda_section(pindas: dict) -> str:
    rows = "".join(
        f'<tr><th scope="row">{_t("上升" if body == "lagna" else GRAHA_ZH[body])}</th>'
        f'<td>{pindas[body]["rasi"]}</td><td>{pindas[body]["graha"]}</td><td>{pindas[body]["sodhya"]}</td></tr>'
        for body in PINDA_ROWS
    )
    return ('<section class="jhora-section"><h4>Pinda</h4><table class="jhora-table"><thead><tr><th></th>'
            '<th>Rasi</th><th>Graha</th><th>Sodhya</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></section>')


def _vaiseshikamsa_section(values: dict) -> str:
    def cell(entry):
        return f'{entry["count"]}' + (f' <small>{escape(entry["name"])}</small>' if entry["name"] else "")
    rows = "".join(
        f'<tr><th scope="row">{_t(GRAHA_ZH[graha])}</th><td>{cell(entry["dasavarga"])}</td>'
        f'<td>{cell(entry["shodasavarga"])}</td></tr>'
        for graha, entry in values.items()
    )
    return ('<section class="jhora-section"><h4>Vaiseshikamsa</h4><table class="jhora-table"><thead><tr><th></th>'
            '<th>Dasavarga</th><th>Shodasavarga</th></tr></thead>'
            f'<tbody>{rows}</tbody></table>'
            f'{_t("落本座或旺宫的分盘张数；2 张起 JHora 才给名称。", tag="p", cls="jhora-note")}</section>')


def render_jhora_panel(chart, as_of: date) -> str:
    systems = jhora_systems(chart)
    if not systems:
        return ""
    moment = datetime.combine(as_of, datetime.min.time())
    sections = []
    if systems.get("panchanga"):
        sections.append(_panchanga_section(systems["panchanga"]))
    if (systems.get("arudhas") or {}).get("d1"):
        sections.append(_arudha_section(systems["arudhas"]["d1"], RASIS.index(chart.lagna_rasi)))
    dashas = [_dasha_section(name, systems["dashas"][name], moment, systems.get("kalachakra"))
              for name, _, _ in DASHA_SYSTEMS if systems["dashas"].get(name)]
    if dashas:
        sections.append(f'<section class="jhora-section">{_t("其他运期", tag="h4")}'
                        f'{_t("按 JHora 8 默认设置计算；Vimshottari 见上方运期卡。", tag="p", cls="jhora-note")}'
                        f'<div class="jhora-dashas">{"".join(dashas)}</div></section>')
    if systems.get("pindas"):
        sections.append(_pinda_section(systems["pindas"]))
    if systems.get("vaiseshikamsa"):
        sections.append(_vaiseshikamsa_section(systems["vaiseshikamsa"]))
    return (
        '<details class="jhora-panel" data-jhora-panel>'
        f'<summary>{_t("JHora 资料", tag="strong")}{_t("五支历 · Arudha · 其他运期 · Pinda", tag="small")}{CHEVRON}</summary>'
        f'<div class="jhora-body">{"".join(sections)}</div></details>'
    )
