"""Fictional charts only. Reference values come from the TwinSky calculation engine."""
from datetime import date, timedelta
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import pytest
from pypdf import PdfReader

from twinsky_engine import (PairChartBundle, ZiShiRule, bazi_chart, bazi_supplement, birth,
                            build_strength_graph, cross_chart_facts, default_engine_config, dual_chart,
                            jhora_systems, pair_ashtakoota, render_varga_chart, render_vedic_chart,
                            render_vedic_svg, report_pdf, transit_snapshot, vedic_chart)
from twinsky_engine.__main__ import main
from twinsky_engine.ashtakoota_card import render_ashtakoota_card
from twinsky_engine.ephemeris import ephemeris_file
from twinsky_engine.fetch import default_ephemeris_path
from twinsky_engine.ids import GRAHAS, VARGAS
from twinsky_engine.jhora_panel import render_jhora_panel
from twinsky_engine.synastry import analyze_pair
from twinsky_engine.time_range import analyze_time_range

HERE = Path(__file__).parent
ZONE = "Asia/Singapore"
EXAMPLE = HERE.parent / "examples" / "fictional-jyotish.pdf"
SYSTEMS = ("vimshottari", "tribhagi", "ashtottari", "yogini", "kalachakra", "narayana",
           "lagna_kendradi", "shoola", "niryana_shoola", "drig", "sudasa", "moola")
NEEDS_EPHEMERIS = pytest.mark.skipif(not ephemeris_file(default_ephemeris_path()).is_file(),
                                     reason="download the DE440 excerpt with python -m twinsky_engine.fetch")


def singapore(precision="exact"):
    return birth("1994-05-12T09:30", lat=1.29, lng=103.85, gender="female", timezone=ZONE,
                 precision=precision)


@pytest.fixture(scope="module")
def bundle():
    return dual_chart(singapore(), timezone=ZONE, annual_years=(1994, 2114))


def test_annual_pillars_and_supplements():
    chart = bazi_chart(singapore(), annual_years=(2023, 2025))
    assert [i.pillar for i in chart.liu_nian] == ["癸卯", "甲辰", "乙巳"]
    assert len(bazi_supplement(chart)["pillars"]) == 4


def test_inexact_time_has_no_exact_report():
    chart = vedic_chart(singapore("unknown"), timezone=ZONE)
    assert not jhora_systems(chart)
    assert render_vedic_svg(chart) == ""
    with pytest.raises(ValueError, match="exact"):
        report_pdf(chart)


def test_dst_gap_and_overlap_are_explicit():
    for time in ("2022-03-13T02:15", "2022-11-06T01:30"):
        with pytest.raises(ValueError, match="夏令时"):
            birth(time, lat=40.71, lng=-74.01, gender="male", timezone="America/New_York")


@NEEDS_EPHEMERIS
def test_dual_and_strength_reference(bundle):
    assert len(bundle.bazi.liu_nian) == 121
    chart = bundle.vedic
    assert chart.lagna_rasi == "gemini"
    assert set(chart.grahas) == set(GRAHAS)
    assert chart.vargas["d9"]["lagna"]["rasi"] == chart.vargas["d60"]["lagna"]["rasi"] == "libra"
    assert chart.ashtakavarga["total_bindus"] == 337
    assert len(chart.karakas) == 8
    assert chart.dashas[0]["start"].date() == date(1992, 10, 21)
    assert all(len(second["subperiods"]) == 9 for first in chart.dashas for second in first["subperiods"])
    systems = jhora_systems(chart)
    assert systems["pindas"]["sun"] == {"rasi": 116, "graha": 89, "sodhya": 205}
    assert systems["panchanga"]["tithi"]["name"] == "Dwitiya"
    assert len(systems["vaiseshikamsa"]) == 9
    graph = build_strength_graph(chart)
    assert graph.value("SB_SUN_TOTAL") == pytest.approx(553.00531, abs=.001)
    assert graph.value("BB_HOUSE1_TOTAL") == pytest.approx(610.41827, abs=.001)
    assert graph.value("VIM_MOON_DASA_TOTAL") == pytest.approx(10.45)
    assert len(transit_snapshot(chart, date(2026, 1, 1))["planets"]) == 9


@NEEDS_EPHEMERIS
def test_all_diagrams_have_twelve_houses_and_arudhas(bundle):
    v = bundle.vedic
    assert set(v.vargas) == set(VARGAS) - {"d1"}
    systems = jhora_systems(v)
    for key in VARGAS:
        svg = render_vedic_svg(v) if key == "d1" else render_varga_chart(v, key)
        root = ET.fromstring(svg)
        assert root.tag == "{http://www.w3.org/2000/svg}svg"
        assert len(root.findall('.//*[@class="chart-item house"]')) == 12
        assert len(systems["arudhas"][key]) == 12
        assert svg.count('class="arudha"') == len(set(systems["arudhas"][key].values()))
    assert "data-dasha-browser" in render_vedic_chart(v, as_of=date(2026, 1, 1))
    assert render_jhora_panel(v, date(2026, 1, 1)).count('class="jhora-dasha"') == 11


@NEEDS_EPHEMERIS
def test_compatibility_and_time_range(bundle):
    other = birth("1985-12-01T23:40", lat=40.71, lng=-74.01, gender="male", timezone="America/New_York")
    other_chart = dual_chart(other, timezone="America/New_York", annual_years=(1985, 2105))
    pair = PairChartBundle(bundle, other_chart)
    result = pair_ashtakoota(bundle, other_chart)
    assert result["directions"][0]["total"] == 27
    assert "data-ashtakoota" in render_ashtakoota_card(result, {"current": "A", "secondary": "B"})
    assert cross_chart_facts(pair, topic="relationship", systems=("bazi", "vedic"))
    assert analyze_pair(pair, as_of=date(2026, 1, 1)).evidence
    value = bundle.vedic.birth
    span = analyze_time_range(value, ZiShiRule.NO_SWITCH, default_engine_config(ZONE),
                              value.raw_datetime, value.raw_datetime + timedelta(minutes=4))
    assert span["segments"][0]["lagna"] == "gemini"


def pages(pdf):
    return [page.extract_text() for page in PdfReader(BytesIO(pdf)).pages]


def test_example_contains_only_the_fictional_report():
    doc = pages(EXAMPLE.read_bytes())
    assert len(doc) == 11
    assert all("FICTIONAL EXAMPLE" in p and f"{i:02d}" in p for i, p in enumerate(doc, 1))
    assert "1994-05-12 09:30:00" in doc[0]
    assert "Asia/Singapore" in doc[0]
    assert {int(x) for x in re.findall(r"D-(\d+)", "".join(doc))} == {int(x[1:]) for x in VARGAS}
    assert all(token not in "".join(doc) for token in ("/Users/", "/private/", "ephe_path", ".bsp"))


@NEEDS_EPHEMERIS
def test_all_report_dates_and_strengths_are_computed(bundle):
    v = bundle.vedic
    pdf = report_pdf(v, fictional=True)
    doc = pages(pdf)
    assert doc == pages(EXAMPLE.read_bytes())
    assert "553.01" in doc[1] and "610.42" in doc[1]
    periods = {"vimshottari": v.dashas, **jhora_systems(v)["dashas"]}
    assert set(periods) == set(SYSTEMS)
    for i, text in enumerate(doc[2:8]):
        names = SYSTEMS[i*2:i*2+2]
        assert all(k.replace("_", " ").title() in text for k in names)
        expected = [sub["start"].date().isoformat() for key in names
                    for main_period in periods[key] for sub in main_period["subperiods"]]
        assert re.findall(r"\d{4}-\d\d-\d\d", text) == expected


@NEEDS_EPHEMERIS
def test_cli_outputs_real_chart_without_paths_or_overwrite(monkeypatch, capsys, tmp_path):
    args = ["twinsky_engine", "1994-05-12T09:30", "--lat", "1.29", "--lng", "103.85",
            "--gender", "female", "--timezone", ZONE]
    monkeypatch.setattr(sys, "argv", args + ["--dual"])
    main()
    raw = capsys.readouterr().out
    data = json.loads(raw)
    assert len(data["jhora"]["dashas"]) == 11
    assert len(data["vedic"]["vargas"]) == 19
    assert "ephemeris_path" not in raw and "ephe_path" not in raw
    target = tmp_path / "report.pdf"
    monkeypatch.setattr(sys, "argv", args + ["--pdf", str(target)])
    main()
    pdf = target.read_bytes()
    doc = pages(pdf)
    assert len(doc) == 11 and "FICTIONAL EXAMPLE" not in doc[0]
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2 and target.read_bytes() == pdf
