"""双盘静态 SVG 渲染。所有可高亮位置均由 ``core.ids`` 生成 ID。"""

from __future__ import annotations

from datetime import date, datetime
from html import escape
import json

from . import ids
from .schema import BaziChart, VedicChart

PILLARS = ("year", "month", "day", "hour")
HIDDEN_LAYERS = ("benqi", "zhongqi", "yuqi")
PILLAR_LABELS = {"year": "年柱", "month": "月柱", "day": "日柱", "hour": "时柱"}
LAYER_LABELS = {"benqi": "本", "zhongqi": "中", "yuqi": "余"}
FIVE_ELEMENT_COLORS = {
    "metal": "#E9C46A",
    "wood": "#66C487",
    "water": "#69A7FF",
    "fire": "#FF6B6B",
    "earth": "#C58A5A",
}
SYMBOL_ELEMENTS = {
    **dict.fromkeys("庚辛申酉", "metal"),
    **dict.fromkeys("甲乙寅卯", "wood"),
    **dict.fromkeys("壬癸亥子", "water"),
    **dict.fromkeys("丙丁巳午", "fire"),
    **dict.fromkeys("戊己辰戌丑未", "earth"),
}
RASI_POSITIONS = {
    "pisces": (0, 0), "aries": (1, 0), "taurus": (2, 0), "gemini": (3, 0),
    "cancer": (3, 1), "leo": (3, 2), "virgo": (3, 3), "libra": (2, 3),
    "scorpio": (1, 3), "sagittarius": (0, 3), "capricorn": (0, 2), "aquarius": (0, 1),
}
RASI_LABELS = {
    "aries": "Ar", "taurus": "Ta", "gemini": "Ge", "cancer": "Cn",
    "leo": "Le", "virgo": "Vi", "libra": "Li", "scorpio": "Sc",
    "sagittarius": "Sg", "capricorn": "Cp", "aquarius": "Aq", "pisces": "Pi",
}
RASI_NAMES_ZH = {
    "aries": "白羊座", "taurus": "金牛座", "gemini": "双子座", "cancer": "巨蟹座",
    "leo": "狮子座", "virgo": "处女座", "libra": "天秤座", "scorpio": "天蝎座",
    "sagittarius": "射手座", "capricorn": "摩羯座", "aquarius": "水瓶座", "pisces": "双鱼座",
}
GRAHA_NAMES_ZH = {
    "sun": "太阳", "moon": "月亮", "mars": "火星", "mercury": "水星",
    "jupiter": "木星", "venus": "金星", "saturn": "土星", "rahu": "罗睺", "ketu": "计都",
}
# Conventional two-letter graha marks keep four residents from colliding in one cell.
GRAHA_MARKS = {
    "sun": "Su", "moon": "Mo", "mars": "Ma", "mercury": "Me",
    "jupiter": "Ju", "venus": "Ve", "saturn": "Sa", "rahu": "Ra", "ketu": "Ke",
}
RASI_ORDER = tuple(RASI_LABELS)
# Chinese pages read the chart in Chinese: one character per graha, two per sign, 升 for the ascendant.
# Other languages keep the conventional two-letter marks. static/i18n.js holds the same table, so a page that
# switches language swaps each [data-chart-mark] without reloading.
CHART_MARKS = {
    "en": {**GRAHA_MARKS, **RASI_LABELS, "lagna": "Lg"},
    "zh-CN": {"sun": "日", "moon": "月", "mars": "火", "mercury": "水", "jupiter": "木", "venus": "金", "saturn": "土",
              "rahu": "罗", "ketu": "计", "aries": "白羊", "taurus": "金牛", "gemini": "双子", "cancer": "巨蟹",
              "leo": "狮子", "virgo": "处女", "libra": "天秤", "scorpio": "天蝎", "sagittarius": "射手",
              "capricorn": "摩羯", "aquarius": "水瓶", "pisces": "双鱼", "lagna": "升"},
    "zh-TW": {"sun": "日", "moon": "月", "mars": "火", "mercury": "水", "jupiter": "木", "venus": "金", "saturn": "土",
              "rahu": "羅", "ketu": "計", "aries": "白羊", "taurus": "金牛", "gemini": "雙子", "cancer": "巨蟹",
              "leo": "獅子", "virgo": "處女", "libra": "天秤", "scorpio": "天蠍", "sagittarius": "射手",
              "capricorn": "摩羯", "aquarius": "水瓶", "pisces": "雙魚", "lagna": "升"},
}


def chart_mark(key: str, language: str | None = None) -> str:
    """The text for one chart mark (a graha, a sign or "lagna") in the page language."""
    marks = CHART_MARKS.get(language or "en", CHART_MARKS["en"])
    return marks.get(key) or CHART_MARKS["en"].get(key) or key[:2].title()


def _mark(key: str, language: str | None) -> str:
    return f'<tspan data-chart-mark="{escape(key)}">{escape(chart_mark(key, language))}</tspan>'


def _i18n(text: str) -> str:
    """Tag a Chinese UI label so the page's i18n runtime swaps it for the chosen language."""
    return f' data-i18n="{escape(text)}"'


def _graha_mark(graha: str) -> str:
    return GRAHA_MARKS.get(graha, escape(graha[:2].title()))


ARUDHA_PER_ROW = 4


def _arudha_marks(arudhas: dict[str, int] | None, rasi: str, x: int, y: int) -> str:
    """The arudha padas in one sign, in small type under the sign name as JHora draws them.

    Two rows of four fit between the sign name and the grahas; a ninth or later pada folds into
    "+n", and the cell's tooltip names them all.
    """
    if not arudhas:
        return ""
    sign = RASI_ORDER.index(rasi)
    names = [name for name, where in arudhas.items() if where == sign]
    if not names:
        return ""
    room = 2 * ARUDHA_PER_ROW
    shown = names if len(names) <= room else [*names[:room - 1], f"+{len(names) - room + 1}"]
    marks = "".join(
        f'<text x="{x + 8 + (index % ARUDHA_PER_ROW) * 21}" y="{y + 35 + (index // ARUDHA_PER_ROW) * 9}">{escape(name)}</text>'
        for index, name in enumerate(shown)
    )
    return f'<g class="arudha" data-arudhas="{escape(" ".join(names))}"><title>{escape(" ".join(names))}</title>{marks}</g>'


def _jhora_arudhas(chart: VedicChart, division: str) -> dict[str, int] | None:
    from .jhora import jhora_systems
    return (jhora_systems(chart).get("arudhas") or {}).get(division)


def render_bazi_details(chart: BaziChart) -> str:
    """格局判断明细保留为隐藏内容，不占用盘面空间。"""
    assessment = chart.ge_ju_assessment
    if not assessment:
        return ""
    lines = [
        f"格局：{chart.ge_ju or '取格未定'}；路径：{chart.ge_ju_variant or '月令取格'}；"
        f"结构判断：{chart.ge_ju_status or '条件待复核'}",
        *(assessment.get("basis") or []),
        *(f"需复核：{item}" for item in assessment.get("conditions", [])),
    ]
    if chart.ge_ju_unavailable_reason and not assessment.get("conditions"):
        lines.append(chart.ge_ju_unavailable_reason)
    for path in assessment.get("paths", []):
        outcome = "条件不成立" if path["outcome"] == "rejected" else path["outcome"]
        lines.append(f"{path['name']}：{outcome}；" + "、".join(
            f"{'✓' if item['passed'] else '×'} {item['label']}" for item in path["checks"]))
    for alternative in assessment.get("alternatives", []):
        lines.append(f"仅作候选假设：若取{alternative['grid']}，该路径为{alternative['status']}；"
                     "未达到透会定格条件，不是已确认格局")
    lines.extend(assessment.get("limitations", []))
    lines.append(f"规则版本：{assessment.get('version', '未标记')}；旧报告不追改")
    return (
        '<details class="bazi-assessment" hidden><summary>格局判断依据</summary>'
        + "".join(f"<p>{escape(line)}</p>" for line in lines) + '</details>'
    )


def render_bazi_chart(chart: BaziChart, *, include_timing: bool = True) -> str:
    """渲染四柱；工作台已有交互时间轴，不再附带静态时间轴。"""
    columns: list[str] = []
    for index, pillar in enumerate(PILLARS):
        x = 20 + index * 126
        stem_id = ids.bz_stem(pillar)
        branch_id = ids.bz_branch(pillar)
        hidden = []
        for layer in HIDDEN_LAYERS:
            stem = chart.hidden_stems[pillar][layer]
            if stem is not None:
                hidden_id = ids.bz_hidden(pillar, layer)
                hidden.append(
                    f'<g id="{hidden_id}" class="chart-item hidden">'
                f'<text x="{x + 50}" y="{194 + len(hidden) * 18}" text-anchor="middle">'
                    f'{LAYER_LABELS[layer]}：{_colored_symbol(stem)}</text></g>'
                )
        columns.append(
            f'<g id="{ids.bz_pillar(pillar)}" class="chart-item pillar">'
            f'<rect x="{x}" y="32" width="100" height="208" rx="4"/>'
            f'<text x="{x + 50}" y="53" text-anchor="middle" class="pillar-label">{PILLAR_LABELS[pillar]}</text>'
            f'<g id="{stem_id}" class="chart-item">'
            f'<text x="{x + 50}" y="91" text-anchor="middle" class="stem">{_colored_symbol(chart.stems[pillar])}</text>'
            f'<text x="{x + 50}" y="111" text-anchor="middle" class="ten-god">'
            f'{escape(chart.shi_shen.get(stem_id, ""))}</text></g>'
            f'<g id="{branch_id}" class="chart-item">'
            f'<text x="{x + 50}" y="151" text-anchor="middle" class="branch">{_colored_symbol(chart.branches[pillar])}</text>'
            f'<text x="{x + 50}" y="174" text-anchor="middle" class="ten-god">地支</text></g>'
            f'{"".join(hidden)}</g>'
        )

    siling_id = ids.bz_siling()
    geju_id = ids.bz_geju()
    xiang = (
        "待裁决"
        if chart.xiang_shen_resolution_status.value in {"pending", "unresolved"}
        else "无"
    )
    if chart.xiang_shen is not None:
        xiang = f"{_colored_symbol(chart.xiang_shen.stem)}（{escape(chart.xiang_shen.ten_god)}）"
    geju_summary = _geju_summary(chart)
    geju_parts = geju_summary.split(" · ")
    geju_lines = [" · ".join(geju_parts[:2]), " · ".join(geju_parts[2:])]
    geju_lines = [line for line in geju_lines if line]
    timeline_offset = 34
    xiaoyun_items = []
    for index, cycle in enumerate(chart.xiao_yun if include_timing else ()):
        x = 18 + index * 50
        xiaoyun_items.append(
            '<g class="xiaoyun">'
            f'<rect x="{x}" y="{325 + timeline_offset}" width="44" height="42" rx="3"/>'
            f'<text x="{x + 22}" y="{343 + timeline_offset}" text-anchor="middle">{_colored_pillar(cycle.pillar)}</text>'
            f'<text x="{x + 22}" y="{358 + timeline_offset}" text-anchor="middle" class="tiny">{cycle.year}</text></g>'
        )

    dayun_y = (407 if xiaoyun_items else 325) + timeline_offset
    dayun_items = []
    for cycle in chart.da_yun if include_timing else ():
        x = 18 + (cycle.index - 1) * 50
        dayun_items.append(
            f'<g id="{cycle.id}" class="chart-item dayun">'
            f'<rect x="{x}" y="{dayun_y}" width="44" height="42" rx="3"/>'
            f'<text x="{x + 22}" y="{dayun_y + 18}" text-anchor="middle">{_colored_pillar(cycle.pillar)}</text>'
            f'<text x="{x + 22}" y="{dayun_y + 33}" text-anchor="middle" class="tiny">{cycle.start_year}</text></g>'
        )

    liunian_items = []
    liunian_columns = 10
    liunian_start_y = dayun_y + 85
    for index, cycle in enumerate(chart.liu_nian if include_timing else ()):
        column = index % liunian_columns
        row = index // liunian_columns
        x = 18 + column * 50
        y = liunian_start_y + row * 49
        liunian_items.append(
            f'<g id="{cycle.id}" class="chart-item liunian">'
            f'<rect x="{x}" y="{y}" width="44" height="41" rx="3"/>'
            f'<text x="{x + 22}" y="{y + 16}" text-anchor="middle">{_colored_pillar(cycle.pillar)}</text>'
            f'<text x="{x + 22}" y="{y + 32}" text-anchor="middle" class="tiny">{cycle.year}</text></g>'
        )
    liunian_rows = max(1, (len(chart.liu_nian) + liunian_columns - 1) // liunian_columns)
    chart_height = liunian_start_y + liunian_rows * 49 + 10 if include_timing else 335
    xiaoyun_label = (
        f'<text x="16" y="{315 + timeline_offset}" class="section-label">小运（交运前）</text>'
        if xiaoyun_items else ""
    )
    continuation = f'<text x="16" y="311">{escape(geju_lines[1])}</text>' if len(geju_lines) > 1 else ""
    timing = (
        f'{xiaoyun_label}{"".join(xiaoyun_items)}'
        f'<text x="16" y="{dayun_y - 10}" class="section-label">大运</text>'
        f'{"".join(dayun_items)}'
        f'<text x="16" y="{liunian_start_y - 10}" class="section-label">流年（立春换年）</text>'
        f'{"".join(liunian_items)}'
    ) if include_timing else ""
    return (
        f'<svg class="chart-svg bazi-svg" data-system="bazi" viewBox="0 0 530 {chart_height}" role="img" aria-label="八字盘">'
        f'<style>{_five_element_css()}</style>'
        '<text x="16" y="20" class="chart-title">八字盘</text>'
        f'{"".join(columns)}'
        f'<g id="{siling_id}" class="chart-item meta"><text x="16" y="268">月令司令：{_colored_symbol(chart.siling)}</text></g>'
        f'<text x="210" y="268" class="meta">日主：{_colored_symbol(chart.day_master)}</text>'
        f'<text x="340" y="268" class="meta">相神：{xiang}</text>'
        f'<g id="{geju_id}" class="chart-item meta" aria-label="{escape(geju_summary)}">'
        f'<text x="16" y="291">{escape(geju_lines[0])}</text>'
        f'{continuation}'
        '</g>'
        f'{timing}</svg>'
    )


def _colored_symbol(symbol: str) -> str:
    """为一个干支字附上统一的五行颜色类。"""
    element = SYMBOL_ELEMENTS.get(symbol)
    if element is None:
        raise ValueError(f"未知干支字：{symbol}")
    return f'<tspan class="element-{element}">{escape(symbol)}</tspan>'


def _colored_pillar(pillar: str) -> str:
    """分别着色一组干支，避免整柱被误用同一种颜色。"""
    return "".join(_colored_symbol(symbol) for symbol in pillar)


def _five_element_css() -> str:
    """生成集中可调的五行配色。"""
    return "".join(
        f".bazi-svg .element-{element}{{fill:{color}}}"
        for element, color in FIVE_ELEMENT_COLORS.items()
    )


def _geju_summary(chart: BaziChart) -> str:
    """展示已固化的格神；成败层未覆盖时公开降级。"""
    if chart.ge_ju is None:
        if chart.ge_ju_candidates:
            candidates = "／".join(item.grid for item in chart.ge_ju_candidates)
            return f"格局：{candidates}（候选待裁决）"
        reason = chart.ge_ju_unavailable_reason or "当前规则尚未完成定格"
        if reason.startswith(("比肩司令", "劫财司令")):
            return f"格局：{reason[:2]}司令（取格待核）"
        return f"格局：规则未覆盖（{reason}）"
    if chart.ge_ju_god is None:
        raise ValueError(f"{chart.ge_ju} 缺少已固化的格神")
    qualifiers = [
        item for item in (chart.ge_ju_clarity, chart.ge_ju_variant, chart.ge_ju_status)
        if item is not None
    ]
    if chart.ge_ju_status is None and chart.ge_ju_unavailable_reason:
        qualifiers.append("条件待复核" if chart.ge_ju_assessment.get("state") == "conditional" else "成败规则待补")
    grid_label = (
        f"{chart.ge_ju}（{'·'.join(qualifiers)}）"
        if qualifiers else chart.ge_ju
    )
    summary = (
        f"格局：{grid_label} · 格神："
        f"{chart.ge_ju_god.stem}（{chart.ge_ju_god.ten_god}）"
    )
    if chart.ge_ju_yong_shen is not None:
        yong = "、".join(chart.ge_ju_yong_shen.ten_gods)
        if chart.ge_ju_yong_shen.primary is not None:
            primary = chart.ge_ju_yong_shen.primary
            yong += f"·主用{primary.stem}（{primary.ten_god}）"
        summary += f" · 用神：{yong}"
    return summary


_CHART_STYLE = """<style>
.chart-svg text{font:12px sans-serif;fill:#152f39}
.chart-svg rect{fill:white;stroke:#8cafae}
.chart-svg .graha text,.chart-svg .lagna text{fill:#006c69;font-weight:bold}
.chart-svg .arudha text{fill:#a74b29;font-size:9px}
.chart-svg .house-number,.chart-svg .tiny{font-size:10px}
.chart-svg .stem,.chart-svg .branch{font-size:26px;font-weight:bold}
</style>"""


def render_vedic_svg(chart: VedicChart, *, language: str | None = None, jhora: bool = True) -> str:
    """Standalone South Indian chart. Arudha padas are optional."""
    if not chart.lagna_rasi:
        return ""
    houses_by_rasi = {data["rasi"]: (number, data) for number, data in chart.houses.items()}
    arudhas = _jhora_arudhas(chart, "d1") if jhora else None
    cells: list[str] = []
    cell_size = 96
    for rasi, (column, row) in RASI_POSITIONS.items():
        number, house = houses_by_rasi[rasi]
        x = column * cell_size
        y = row * cell_size
        planet_items = []
        planet_index = 0
        for graha, data in chart.grahas.items():
            if data["rasi"] == rasi:
                planet_items.append(
                    f'<g id="{ids.vd_graha(graha)}" class="chart-item graha">'
                    f'<text x="{x + 8 + (planet_index % 3) * 30}" y="{y + 55 + (planet_index // 3) * 16}">'
                    f'{_mark(graha, language)}</text></g>'
                )
                planet_index += 1
        lagna = ""
        if rasi == chart.lagna_rasi:
            lagna = (
                f'<g id="{ids.vd_lagna()}" class="chart-item lagna">'
                f'<text x="{x + 74}" y="{y + 21}" text-anchor="middle">{_mark("lagna", language)}</text></g>'
            )
        cells.append(
            f'<g id="{ids.vd_house(number)}" class="chart-item house" data-rasi="{rasi}">'
            f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}"/>'
            f'<g id="{ids.vd_rasi(rasi)}" class="chart-item rasi">'
            f'<text x="{x + 8}" y="{y + 20}">{_mark(rasi, language)}</text></g>'
            f'<text x="{x + 88}" y="{y + 88}" text-anchor="end" class="house-number">{number}</text>'
            f'{_arudha_marks(arudhas, rasi, x, y)}{lagna}{"".join(planet_items)}</g>'
        )
    profile_rows = (
        ("上升", chart.lagna_rasi),
        ("月亮", str(chart.grahas["moon"]["rasi"])),
        ("太阳", str(chart.grahas["sun"]["rasi"])),
    )
    profile = "".join(
        f'<text x="{64 + index * 128}" y="405" text-anchor="middle" class="tiny"{_i18n(label)}>{escape(label)}</text>'
        f'<text x="{64 + index * 128}" y="426" text-anchor="middle" class="rasi"{_i18n(RASI_NAMES_ZH[rasi])}>{RASI_NAMES_ZH[rasi]}</text>'
        for index, (label, rasi) in enumerate(profile_rows)
    )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="chart-svg vedic-svg" data-system="vedic" viewBox="0 0 384 436" role="img" aria-label="南印度式印度占星盘" data-i18n-aria-label="南印度式印度占星盘">'
        f'{_CHART_STYLE}{"".join(cells)}'
        f'<g class="d1-profile">{profile}</g></svg>'
    )


def render_vedic_chart(chart: VedicChart, *, as_of: date | None = None, language: str | None = None,
                       jhora: bool = True) -> str:
    """D1 with HTML dasha cards. Use render_vedic_svg for a standalone file."""
    svg = render_vedic_svg(chart, language=language, jhora=jhora)
    if not svg:
        return ""
    as_of = as_of or date.today()
    payload = json.dumps(dasha_browser_data(chart, as_of), ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/")
    return (
        '<div class="vedic-d1" data-dasha-browser>'
        f'<div class="vedic-d1-fit">{svg}{_active_dasha_cards(chart, as_of)}</div>'
        '<div class="dasha-timeline" data-dasha-timeline hidden></div>'
        f'<script type="application/json" data-dasha-data>{payload}</script></div>'
    )


def render_varga_chart(chart: VedicChart, division: str, language: str | None = None, *, jhora: bool = True) -> str:
    """渲染任一已开放分盘，并为上升、宫位、星座和九曜绑定独立 ID。"""
    if division not in ids.VARGAS or division == "d1":
        raise ValueError(f"暂不支持的分盘：{division}")
    varga = chart.vargas.get(division)
    if varga is None:
        return ""
    arudhas = _jhora_arudhas(chart, division) if jhora else None
    lagna_rasi = str(varga["lagna"]["rasi"])
    lagna_index = RASI_ORDER.index(lagna_rasi)
    cells: list[str] = []
    cell_size = 96
    for rasi, (column, row) in RASI_POSITIONS.items():
        house = (RASI_ORDER.index(rasi) - lagna_index) % len(RASI_ORDER) + 1
        x = column * cell_size
        y = row * cell_size
        resident_grahas = [
            graha for graha, data in varga["grahas"].items()
            if data["rasi"] == rasi
        ]
        planet_items = []
        for planet_index, graha in enumerate(resident_grahas):
            planet_items.append(
                f'<g id="{ids.vd_graha(graha, division)}" class="chart-item graha">'
                f'<text x="{x + 8 + (planet_index % 3) * 30}" '
                f'y="{y + 55 + (planet_index // 3) * 16}">'
                f'{_mark(graha, language)}</text></g>'
            )
        lagna = ""
        if rasi == lagna_rasi:
            lagna = (
                f'<g id="{ids.vd_lagna(division)}" class="chart-item lagna">'
                f'<text x="{x + 74}" y="{y + 21}" text-anchor="middle">{_mark("lagna", language)}</text></g>'
            )
        cells.append(
            f'<g id="{ids.vd_house(house, division)}" class="chart-item house" data-rasi="{rasi}">'
            f'<rect x="{x}" y="{y}" width="{cell_size}" height="{cell_size}"/>'
            f'<g id="{ids.vd_rasi(rasi, division)}" class="chart-item rasi">'
            f'<text x="{x + 8}" y="{y + 20}">{_mark(rasi, language)}</text></g>'
            f'<text x="{x + 88}" y="{y + 88}" text-anchor="end" class="house-number">{house}</text>'
            f'{_arudha_marks(arudhas, rasi, x, y)}{lagna}{"".join(planet_items)}</g>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" class="chart-svg varga-svg" data-system="vedic" viewBox="0 -30 384 414" role="img" aria-label="{division.upper()} 印度占星分盘">'
        f'{_CHART_STYLE}<text x="6" y="-8" class="chart-title" data-i18n="{{division}} 分盘" '
        f'data-i18n-values=\'{{"division": "{division.upper()}"}}\'>{division.upper()} 分盘</text>{"".join(cells)}</svg>'
    )


DASHA_CARD_LABELS = ("当前大运", "当前二级运", "当前三级运")
DASHA_CHEVRON = (
    '<svg class="dasha-card-chevron" aria-hidden="true" viewBox="0 0 12 12"><path d="m3 4.5 3 3 3-3"/></svg>'
)


def _active_dasha_path(chart: VedicChart, as_of: date) -> list[int]:
    """Indices of the MD/AD/PD in force at the start of ``as_of`` (local midnight, [start, end))."""
    moment = datetime.combine(as_of, datetime.min.time())
    path: list[int] = []
    periods = chart.dashas
    while periods:
        index = next(
            (index for index, period in enumerate(periods) if period["start"] <= moment < period["end"]),
            None,
        )
        if index is None:
            break
        path.append(index)
        periods = periods[index].get("subperiods", [])
    return path


def _active_dasha_cards(chart: VedicChart, as_of: date) -> str:
    """当前大运、二级运、三级运三张卡；卡片 ID 即时间类 Evidence 在盘面上的落点。"""
    cards: list[str] = []
    periods = chart.dashas
    for level, index in enumerate(_active_dasha_path(chart, as_of)[:3]):
        period = periods[index]
        lord = GRAHA_NAMES_ZH.get(str(period["lord"]), str(period["lord"]))
        # A pratyantardasha lasts days to months, so it is dated to the day. The card stays
        # compact (label and lord); the dates are its tooltip and the centre of the opened wheel.
        pattern = "%Y.%m.%d" if level == 2 else "%Y.%m"
        label = DASHA_CARD_LABELS[level]
        span = f'{period["start"].strftime(pattern)}—{period["end"].strftime(pattern)}'
        cards.append(
            f'<button type="button" id="{period["id"]}" class="dasha-card chart-item dasha d1-dasha" '
            f'data-dasha-level="{level}" aria-expanded="false" title="{span}">'
            f'<span class="dasha-card-label"{_i18n(label)}>{label}</span>'
            f'<strong{_i18n(lord)}>{escape(lord)}</strong>{DASHA_CHEVRON}</button>'
        )
        periods = period.get("subperiods", [])
    # data-system makes the row a place the evidence code looks for highlight IDs, like the chart itself.
    return f'<div class="dasha-cards" data-system="vedic">{"".join(cards)}</div>'


def dasha_browser_data(chart: VedicChart, as_of: date) -> dict[str, object]:
    """The whole MD/AD/PD tree for the period timeline, as compact as the page can carry.

    Each period is ``[lord index, local start date, children]``; it ends where the next one at its
    level begins (the engine gives neighbours one shared instant), and the last ends at ``end``.
    ``current`` is the server's own choice of the periods in force, so the page never re-decides it.
    """
    lords = list(GRAHA_NAMES_ZH)

    def node(period: dict[str, object]) -> list[object]:
        item: list[object] = [lords.index(str(period["lord"])), period["start"].date().isoformat()]  # type: ignore[union-attr]
        children = period.get("subperiods") or []
        if children:
            item.append([node(child) for child in children])  # type: ignore[union-attr]
        return item

    return {
        "lords": lords,
        "names": [GRAHA_NAMES_ZH[lord] for lord in lords],
        "tree": [node(period) for period in chart.dashas],
        "end": chart.dashas[-1]["end"].date().isoformat() if chart.dashas else None,
        "current": _active_dasha_path(chart, as_of),
    }
