"""Eleven-page Jyotish reference report. Independent TwinSky layout, all text and diagrams vector."""
from __future__ import annotations

from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3
from reportlab.pdfgen.canvas import Canvas

from ._vendor.dashaflow.nakshatra import get_nakshatra
from .ids import GRAHAS, RASIS, VARGAS
from .jhora import jhora_systems
from .jhora.common import ChartInputs, SEVEN
from .jhora.panchanga import panchanga_line
from .jhora.pinda import bhinnashtakavargas
from .schema import VedicChart
from .strength_engine import build_strength_graph

W, H = A3
M = 42
SPAN = W - 2 * M
INK, TEAL, RUST = "#152F39", "#006C69", "#A74B29"
MUTED, RULE, PALE, PAPER = "#496372", "#BCD1D0", "#EEF5F4", "#FFFFFF"
SANS, BOLD, SERIF = "Helvetica", "Helvetica-Bold", "Times-Roman"
SIGNS = dict(zip(RASIS, "Ar Ta Ge Cn Le Vi Li Sc Sg Cp Aq Pi".split()))
PLANETS = dict(zip(GRAHAS, "Su Mo Ma Me Ju Ve Sa Ra Ke".split()))
LORD = {**PLANETS, **SIGNS}
VARGA_TITLE = dict(zip(VARGAS, (
    "Rasi", "Hora", "Drekkana", "Chaturthamsa", "Panchamsa", "Shashthamsa",
    "Saptamsa", "Ashtamsa", "Navamsa", "Dasamsa", "Rudramsa", "Dwadasamsa",
    "Shodasamsa", "Vimsamsa", "Chaturvimsamsa", "Nakshatramsa", "Trimsamsa",
    "Khavedamsa", "Akshavedamsa", "Shashtiamsa",
), strict=True))
# Index 0 is Aries. Positions run clockwise around a South Indian chart.
CELLS = ((1, 0), (2, 0), (3, 0), (3, 1), (3, 2), (3, 3),
         (2, 3), (1, 3), (0, 3), (0, 2), (0, 1), (0, 0))
PERIOD_PAGES = (
    ("vimshottari", "tribhagi"), ("ashtottari", "yogini"),
    ("kalachakra", "narayana"), ("lagna_kendradi", "shoola"),
    ("niryana_shoola", "drig"), ("sudasa", "moola"),
)


class _Page:
    def __init__(self, canvas, page, section, title, note):
        self.c = canvas
        self.text(M, 39, "TwinSky", 20, SERIF, INK)
        self.text(M+90, 38, "J Y O T I S H    /    " + section.upper(), 10, BOLD, TEAL)
        if canvas.fictional:
            self.text(W-M-90, 39, "FICTIONAL EXAMPLE", 10, BOLD, RUST, right=True)
        self.text(W-M, 39, f"{page:02d}   /   11", 12, BOLD, INK, right=True)
        self.rule(53)
        self.text(M, 91, title, 32, SERIF, INK, limit=SPAN)
        self.text(M, 114, note, 12, SANS, MUTED, limit=SPAN)
        self.rule(H-48)
        self.text(M, H-27, "TWINSKY ENGINE     /     JPL DE440     +     TRUE CITRA", 9, BOLD, TEAL)
        self.text(W-M, H-27, "Sidereal zodiac    /    Whole-sign houses", 10, SANS, MUTED, right=True)

    def text(self, x, y, value, size=11, font=SANS, color=INK, *, limit=None, center=False, right=False):
        s = str(value)
        if limit:
            width = self.c.stringWidth(s, font, size)
            if width > limit:
                size *= limit / width
        self.c.setFillColor(HexColor(color))
        self.c.setFont(font, size)
        draw = self.c.drawCentredString if center else self.c.drawRightString if right else self.c.drawString
        draw(x, H-y, s)

    def fill(self, x, y, w, h, color):
        self.c.setFillColor(HexColor(color))
        self.c.rect(x, H-y-h, w, h, fill=1, stroke=0)

    def rule(self, y):
        self.c.setStrokeColor(HexColor(RULE))
        self.c.setLineWidth(.6)
        self.c.line(M, H-y, W-M, H-y)

    def label(self, y, name, detail=""):
        self.text(M, y, name, 16, BOLD, TEAL)
        self.text(W-M, y, detail, 10, SANS, MUTED, right=True, limit=SPAN*.6)

    def table(self, y, columns, rows, weights, height=20):
        widths = [SPAN * n / sum(weights) for n in weights]
        for i, row in enumerate([columns, *rows]):
            self.fill(M, y, SPAN, height, INK if not i else PALE if i % 2 else PAPER)
            x = M
            for j, (cell, w) in enumerate(zip(row, widths, strict=True)):
                color = PAPER if not i else TEAL if not j else INK
                self.text(x + 6 if not j else x + w / 2, y + height/2 + 3.7, cell,
                          10.4 if not i else 11, BOLD if not i or not j else SANS,
                          color, center=bool(j), limit=w-9)
                x += w
            y += height
        self.rule(y)


def _chart(p, chart, systems, division, left, top, side):
    if division == "d1":
        asc, grahas = chart.lagna_rasi, chart.grahas
    else:
        data = chart.vargas[division]
        asc, grahas = data["lagna"]["rasi"], data["grahas"]
    marks = systems["arudhas"][division]
    cell = side/4
    p.fill(left+cell, top+cell, cell*2, cell*2, PALE)
    for index, (col, row) in enumerate(CELLS):
        sign = RASIS[index]
        x, y = left + col*cell, top + row*cell
        p.fill(x, y, cell, cell, "#FBF3E9" if sign == asc else PAPER)
        p.text(x+6, y+14, SIGNS[sign], 10, BOLD, MUTED)
        house = (index - RASIS.index(asc)) % 12 + 1
        p.text(x+cell-6, y+14, f"H{house}", 9, SANS, MUTED, right=True)
        bodies = (["As"] if sign == asc else []) + [
            code for body, code in PLANETS.items() if grahas[body]["rasi"] == sign]
        labels = [key for key, value in marks.items() if value == index]
        # Split crowded cells rather than hiding a graha or an Arudha.
        for tokens, count, size, font, color, baseline in (
                (bodies, 4, 12, BOLD, INK, 28), (labels, 4, 9.5, SANS, RUST, 60)):
            lines = (len(tokens)+count-1)//count
            baseline = min(baseline, cell - 6 - 11*(lines-1))
            for i in range(0, len(tokens), count):
                p.text(x+cell/2, y+baseline+i//count*11, "  ".join(tokens[i:i+count]),
                       size, font, color, center=True, limit=cell-7)
    p.c.setStrokeColor(HexColor("#8CAFAE"))
    p.c.setLineWidth(.85)
    p.c.rect(left, H-top-side, side, side, fill=0, stroke=1)
    for i in (1, 3):
        p.c.line(left+i*cell, H-top, left+i*cell, H-top-side)
        p.c.line(left, H-top-i*cell, left+side, H-top-i*cell)
    for i in (0, 3):
        p.c.line(left+2*cell, H-top-i*cell, left+2*cell, H-top-(i+1)*cell)
        p.c.line(left+i*cell, H-top-2*cell, left+(i+1)*cell, H-top-2*cell)
    x = left+side/2
    p.text(x, top+side/2-14, division.upper().replace("D", "D-"), 29, SERIF, TEAL, center=True)
    p.text(x, top+side/2+8, VARGA_TITLE[division], 13, BOLD, INK, center=True, limit=2*cell-10)
    p.text(x, top+side/2+30, "Ascendant   /   " + asc.title(), 10, SANS, MUTED, center=True)


def _natal(c, chart, systems, inputs):
    b = chart.birth
    cfg = chart.calculation_config
    context = cfg["astronomy_context"]
    note = (f'{b.raw_datetime.isoformat(sep=" ")}    /    {cfg["timezone"]}    /    '
            f'{b.lat:.5f} latitude, {b.lng:.5f} longitude    /    {cfg["node_type"].replace("_", " ")}'
            f'    /    {cfg["varga_profile"]}')
    p = _Page(c, 1, "Natal chart", "Birth sky & panchanga", note)
    p.fill(M, 133, SPAN, 68, PALE)
    lines = list(panchanga_line(systems["panchanga"]).values())
    for i, line in enumerate(lines):
        p.text(M+12, 151+18*i, line, 11.5, BOLD if not i else SANS, TEAL if not i else INK, limit=SPAN*.62)
    p.text(W-M-12, 155, f'Ayanamsa    {context["ayanamsa_unrounded"]:.6f}°', 11, BOLD, TEAL, right=True)
    p.text(W-M-12, 182, f'Sree Lagna    {systems["sree_lagna"]:.6f}°', 11, SANS, INK, right=True)
    p.label(232, "Longitudes", "R = retrograde    /    Positions are sidereal")
    karakas = {v["graha"]: key for key, v in chart.karakas.items()}
    rows = []
    for body in ("lagna", *GRAHAS):
        lon = inputs.longitudes[body]
        nak = get_nakshatra(lon)
        point = chart.grahas.get(body, {})
        rows.append([body.title(), f"{lon:.6f}°", RASIS[inputs.sign(body)].title(),
                     f"{lon % 30:.5f}°", point.get("house", 1), nak["name"], nak["pada"],
                     "R" if point.get("retrograde") else "-", karakas.get(body, "-")])
    p.table(244, ["Body", "Longitude", "Sign", "In sign", "House", "Nakshatra", "Pada", "Motion", "Karaka"],
            rows, [10, 12, 12, 11, 7, 17, 6, 8, 15], 19)
    side = (SPAN-22)/2
    for i, key in enumerate(("d1", "d9")):
        _chart(p, chart, systems, key, M+i*(side+22), 478, side)
    p.label(881, "Avasthas", "As = ascendant    /    Rust labels show Arudhas")
    rows = []
    for body in GRAHAS:
        a = chart.avasthas[body]
        rows.append([body.title(), a["baladi"], a["jagratadi"], a["shayanadi"], ", ".join(a["mood"])])
    p.table(895, ["Body", "Age", "Alertness", "Activity", "Mood"], rows, [10, 13, 15, 18, 44], 22)


def _number(v):
    return "-" if v is None else f"{v:.2f}"


def _strengths(c, chart, systems, inputs):
    graph = build_strength_graph(chart)
    val = graph.value
    p = _Page(c, 2, "Strengths", "Planetary & house strengths",
              "Values are rounded after calculation. A dash marks a component the engine could not evaluate.")
    p.label(153, "Ashtakavarga  /  Pinda", "SAV sums the seven planetary rows    /    Pindas after reduction")
    bav = bhinnashtakavargas(inputs)
    rows = []
    for body, points in bav.items():
        data = systems["pindas"][body]
        rows.append([body.title(), *points, sum(points), data["rasi"], data["graha"], data["sodhya"]])
    sav = chart.ashtakavarga["sarvashtakavarga"]
    rows.append(["SAV", *[sav[s] for s in RASIS], sum(sav.values()), "-", "-", "-"])
    p.table(165, ["Body", *SIGNS.values(), "Sum", "Rasi", "Graha", "Sodhya"], rows,
            [2, *([1]*12), 1.3, 1.4, 1.5, 1.6], 19)
    p.label(390, "Shadbala  /  Ishta & Kashta", "Six strengths and total in virupas    /    60 virupas = 1 rupa")
    rows = []
    for body in SEVEN:
        name = body.upper()
        values = [val(f"SB_{name}_{key}") for key in
                  ("STHANA", "DIG", "KALA", "CHESHTA", "NAISARGIKA", "DRIK", "TOTAL", "TOTAL_RUPA", "STRENGTH_PERCENT")]
        values.extend(val(f"IK_{name}_{key}") for key in ("ISHTA", "KASHTA"))
        rows.append([body.title(), *map(_number, values)])
    p.table(403, ["Body", "Sthana", "Dig", "Kala", "Cheshta", "Naisargika", "Drik", "Total", "Rupas", "Ratio %", "Ishta", "Kashta"],
            rows, [1.25, 1, .85, 1, 1, 1.2, .85, 1, .9, 1, .86, .86], 20)
    p.label(601, "Bhava Bala", "Equal house midpoints from the ascendant")
    rows = []
    for h in range(1, 13):
        values = [val(f"BB_HOUSE{h}_{key}") for key in ("LORD", "DIG", "DRIG", "TOTAL", "TOTAL_RUPA")]
        rows.append([f"H{h}", chart.houses[h]["rasi"].title(), chart.houses[h]["lord"].title(), *map(_number, values)])
    p.table(615, ["House", "Sign", "Lord", "Lord Bala", "Dig Bala", "Drig Bala", "Total", "Rupas"], rows,
            [.7, 1.2, 1, 1, 1, 1, 1, 1], 18)
    p.label(887, "Vimsopaka  /  Vaiseshikamsa", "Weighted points out of 20 and percentage    /    Count and designation")
    rows = []
    for body in GRAHAS:
        values = []
        for key in ("SHAD", "SAPTA", "DASA", "SHODASA"):
            prefix = f"VIM_{body.upper()}_{key}_"
            values.append(f'{_number(val(prefix+"TOTAL"))}  ({_number(val(prefix+"PERCENT"))}%)')
        for group in ("dasavarga", "shodasavarga"):
            v = systems["vaiseshikamsa"][body][group]
            values.append(f'{v["count"]}  {v["name"] or ""}'.strip())
        rows.append([body.title(), *values])
    p.table(901, ["Body", "Shad", "Sapta", "Dasa", "Shodasa", "Dasa count", "Shodasa count"],
            rows, [.75, 1, 1, 1, 1, 1.15, 1.2], 21)


def _period_page(c, page, names, schedules, systems):
    labels = [name.replace("_", " ").title() for name in names]
    p = _Page(c, page, "Dasha tables", " & ".join(labels),
              "Each row is a mahadasha. Read across for antardasha lords and their local start dates, including the first day.")
    p.fill(M, 134, SPAN, 46, PALE)
    for y, title, legends in ((152, "Grahas", PLANETS), (170, "Signs", SIGNS)):
        p.text(M+10, y, title, 10, BOLD, TEAL)
        p.text(M+73, y, "    ".join(f"{code} {name.title()}" for name, code in legends.items()),
               10.2, SANS, MUTED, limit=SPAN-85)
    row_h = min(37, 793 / sum(len(schedules[name]) for name in names))
    y = 218
    for name, label in zip(names, labels):
        periods = schedules[name]
        detail = "Planetary periods" if periods[0]["lord"] in GRAHAS else "Sign periods"
        if name == "kalachakra":
            k = systems["kalachakra"]
            detail = (f'Pada {k["pada"]}   /   {"Savya" if k["savya"] else "Apasavya"}   /   '
                      f'Paramayush {k["paramayush"]}   /   Deha {RASIS[k["deha"]].title()}   /   '
                      f'Jiva {RASIS[k["jiva"]].title()}')
        if name == "moola":
            detail = "Experimental ordering for tied signs. See the comparison notes."
        p.label(y, label, detail)
        y += 13
        for i, md in enumerate(periods):
            p.fill(M, y, SPAN, row_h-.6, PALE if i % 2 == 0 else "#F7F9FA")
            p.fill(M, y, 85, row_h-.6, INK if i % 2 == 0 else "#264753")
            lord = md["lord"].title()
            if md.get("name"):
                lord = f'{md["name"]} / {LORD[md["lord"]]}'
            p.text(M+42, y+row_h/2+3.5, lord, 10.5, BOLD, PAPER, center=True, limit=78)
            width = (SPAN-85)/len(md["subperiods"])
            for j, sub in enumerate(md["subperiods"]):
                x = M+85+width*(j+.5)
                p.text(x, y+row_h/2-1.7, LORD[sub["lord"]], 9, BOLD, TEAL, center=True)
                p.text(x, y+row_h/2+8, sub["start"].date().isoformat(), 9.6, SANS, INK,
                       center=True, limit=width-4)
            y += row_h
        y += 42
    p.text(M, 1123, "Vimshottari follows civil time at the birthplace. The other systems use its UTC offset at birth.",
           10.5, SANS, MUTED)


def _varga_page(c, page, chart, systems, keys):
    p = _Page(c, page, "Divisional charts", "Vargas   /   " + "    ".join(k.upper() for k in keys),
              "As = ascendant. Each sign stays in the same cell. H1 to H12 mark houses. Arudha labels appear in rust.")
    size = 316
    for i, key in enumerate(keys):
        _chart(p, chart, systems, key, M+28+(SPAN/2+14)*(i % 2), 144+330*(i//2), size)


def render(chart: VedicChart, *, fictional: bool = False) -> bytes:
    """Return a complete PDF, refusing unavailable sections instead of silently omitting them."""
    systems = jhora_systems(chart)
    if not systems:
        raise ValueError("An exact birth time is required for an eleven-page report")
    missing = [key for key, value in {**systems, **systems["dashas"]}.items() if value is None]
    if missing:
        raise ValueError("Unavailable report sections: " + ", ".join(missing))
    inputs = ChartInputs.from_chart(chart)
    buf = BytesIO()
    canvas = Canvas(buf, pagesize=A3, invariant=1, pageCompression=1)
    canvas.fictional = fictional
    canvas.setCreator("TwinSky Engine")
    canvas.setTitle("TwinSky | Jyotish reference report")
    canvas.setAuthor("TwinSky Engine")
    canvas.setSubject("Sidereal charts, strengths and dasha tables")
    _natal(canvas, chart, systems, inputs)
    canvas.showPage()
    _strengths(canvas, chart, systems, inputs)
    canvas.showPage()
    schedules = {"vimshottari": chart.dashas, **systems["dashas"]}
    for page, pair in enumerate(PERIOD_PAGES, 3):
        _period_page(canvas, page, pair, schedules, systems)
        canvas.showPage()
    remaining = [key for key in VARGAS if key not in ("d1", "d9")]
    for page in range(9, 12):
        start = (page-9)*6
        _varga_page(canvas, page, chart, systems, remaining[start:start+6])
        canvas.showPage()
    canvas.save()
    return buf.getvalue()
