"""Public Bazi supplements around the unchanged, highlightable core chart."""

from html import escape
from xml.etree import ElementTree as ET

from twinsky_engine import ids
from twinsky_engine.chart_svg import (
    PILLAR_LABELS,
    render_bazi_chart as _render_bazi_chart,
    render_bazi_details as _render_bazi_details,
)

from .bazi_supplement import bazi_supplement, has_exact_bazi_time


_BASIS_LABELS = {
    "year_branch": "年支", "day_branch": "日支", "year_stem": "年干",
    "day_stem": "日干", "month_branch": "月支",
    "year_nayin": "年柱纳音", "day_nayin": "日柱纳音", "day_pillar": "日柱",
}
_FEATURED = ("tianyi", "wenchang", "taohua", "yima", "huagai")


def _label(text):
    value = escape(str(text))
    return f'<span data-i18n="{value}">{value}</span>'


def _star(star, pillar):
    bases = []
    for base in star["bases"]:
        bases.append(
            '<li>' + _label(_BASIS_LABELS[base["basis"]])
            + f'<b>{escape(base["anchor"])}</b><span aria-hidden="true"> → </span>'
            + f'<b>{escape(base["target"])}</b></li>'
        )
    return (
        f'<details class="bazi-star" data-pillar="{pillar}" '
        f'data-shensha="{escape(star["key"])}" '
        f'data-refs="{escape(" ".join(star["refs"]))}">'
        f'<summary>{_label(star["name"])}</summary>'
        '<div class="bazi-star-basis">'
        f'<p>{_label("基准")}<span aria-hidden="true"> → </span>{_label("对应")}</p>'
        f'<ul>{"".join(bases)}</ul>'
        f'<p>{_label("命中柱位")} · {_label(PILLAR_LABELS[pillar])}</p>'
        '</div></details>'
    )


def _framed_chart(svg, supplement, ganzhi):
    """Reuse the core SVG elements inside four equal-height responsive cards."""
    root = ET.fromstring(svg)
    children = list(root)
    height = int(root.attrib["viewBox"].split()[-1])
    boundary = next(i for i, node in enumerate(children) if node.get("id") == ids.bz_siling())
    encode = lambda nodes: "".join(ET.tostring(node, encoding="unicode") for node in nodes)
    pillars = {node.get("id"): node for node in children[:boundary] if "pillar" in node.get("class", "").split()}
    heading = encode(node for node in children[:boundary] if node.get("id") not in pillars)
    cards = []
    panels = []
    for index, pillar in enumerate(ids.PILLARS):
        stars = sorted(supplement["pillars"][pillar]["shensha"], key=lambda item:
                       _FEATURED.index(item["key"]) if item["key"] in _FEATURED else len(_FEATURED))
        if supplement["pillars"][pillar]["xunkong"]:
            stars.append({
                "key": "xunkong", "name": "空亡（日旬）",
                "bases": [{"basis": "day_pillar", "anchor": ganzhi["day"], "target": ganzhi[pillar][1]}],
                "refs": [ids.bz_pillar("day"), ids.bz_branch(pillar)],
            })
        star_markup = "".join(_star(star, pillar) for star in stars)
        cards.append(
            '<div class="bazi-pillar-card">'
            f'<svg class="chart-svg bazi-svg bazi-pillar-svg" viewBox="{20 + index * 126} 32 100 208" '
            f'role="img" aria-label="{PILLAR_LABELS[pillar]}">'
            + encode([pillars[ids.bz_pillar(pillar)]]) + '</svg>'
            + f'<button type="button" class="bazi-shensha-toggle" data-bazi-shensha-toggle="{pillar}" aria-expanded="false">'
            + _label("神煞") + f'<span aria-hidden="true"> · </span><span>{len(stars)}</span>'
            + '<span class="bazi-shensha-chevron" aria-hidden="true"></span></button></div>'
        )
        panels.append(
            f'<section class="bazi-shensha-panel" data-bazi-shensha-panel="{pillar}" hidden>'
            + '<h4>' + _label(PILLAR_LABELS[pillar]) + '<span aria-hidden="true"> · </span>' + _label("神煞") + '</h4>'
            + '<div class="bazi-star-list">'
            + (star_markup or '<span class="bazi-empty" aria-hidden="true">—</span>')
            + '</div></section>'
        )
    return (
        '<svg class="chart-svg bazi-svg" viewBox="0 0 530 32" role="img" aria-label="八字盘">'
        + heading + '</svg><div class="bazi-pillar-grid">' + "".join(cards) + '</div>'
        + "".join(panels)
        + f'<svg class="chart-svg bazi-svg bazi-meta-svg" viewBox="0 248 530 {height - 248}" role="img" aria-label="八字格局">'
        + encode(children[boundary:]) + '</svg>'
    )


def render_bazi_chart(chart, *, include_timing=True):
    """Keep core SVG IDs intact; uncertain birth times never display a sampled chart."""
    supplement = bazi_supplement(chart)
    if supplement["status"] != "calculated":
        return (
            '<div class="bazi-presentation bazi-time-unconfirmed" data-system="bazi">'
            f'<div id="{ids.bz_geju()}" class="chart-item">'
            f'<h3>{_label("出生时间待确认")}</h3>'
            f'<p>{_label("确认出生时间后显示完整四柱及神煞。")}</p></div></div>'
        )
    return (
        '<div class="bazi-presentation" data-system="bazi">'
        + _framed_chart(
            _render_bazi_chart(chart, include_timing=include_timing),
            supplement, chart.pillars,
        ) + '</div>'
    )


def render_bazi_details(chart):
    return _render_bazi_details(chart) if has_exact_bazi_time(chart) else ""
