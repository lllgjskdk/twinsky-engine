<p align="center">
  <a href="https://twinsky-ai.com/?utm_source=github&utm_medium=readme&utm_campaign=engine"><img src="docs/twinsky-banner.png" alt="TwinSky: BaZi and Jyotish, two charts from one birth moment" width="100%"></a>
</p>

<p align="center">
  <a href="https://twinsky-ai.com/?utm_source=github&utm_medium=readme&utm_campaign=engine"><img src="https://img.shields.io/badge/try%20it%20free-twinsky--ai.com-111111?style=flat-square" alt="Try TwinSky free"></a>
  <a href="https://github.com/lllgjskdk/twinsky-engine/actions/workflows/tests.yml"><img src="https://github.com/lllgjskdk/twinsky-engine/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT"></a>
</p>

# TwinSky Engine

**Cast BaZi and Jyotish from one local birth time.** The Python package calculates 20 charts including D1, 12 dasha systems, planetary and house strengths, cross-chart contacts and 36-point Ashtakoota matching. Generate an eleven-page PDF on your own machine.

[中文说明](README.zh-CN.md) · [Fictional 11-page report](examples/fictional-jyotish.pdf) · [Methods and known differences](docs/JHORA_PARITY.md) · [Use TwinSky online](https://twinsky-ai.com/?utm_source=github&utm_medium=readme&utm_campaign=engine)

## Try it locally

Use Python 3.11 or later in a virtual environment. From a checkout of this repository run

```sh
python -m pip install '.[pdf]'
python -m twinsky_engine.fetch
python examples/jyotish_report.py
```

The last command rebuilds the fictional sample in `examples/`. The fetch command downloads an approximately 83 MB JPL DE440 excerpt and verifies its SHA-256. Set `TWINSKY_EPHE_PATH` to use a directory other than `~/.twinsky-engine`. BaZi works without this download. Install with `python -m pip install .` if you do not need PDF generation.

```python
from pathlib import Path
from twinsky_engine import (
    birth, dual_chart, jhora_systems, build_strength_graph,
    render_vedic_svg, render_varga_chart, report_pdf,
)

zone = "Asia/Singapore"
value = birth("1994-05-12T09:30", lat=1.29, lng=103.85, gender="female", timezone=zone)
chart = dual_chart(value, timezone=zone, annual_years=(2025, 2035))
print(chart.bazi.pillars)                 # 甲戌 己巳 戊戌 丙辰
print(chart.vedic.lagna_rasi)            # gemini
print(chart.vedic.vargas["d9"]["lagna"]["rasi"])  # libra
print(jhora_systems(chart.vedic)["panchanga"])
print(build_strength_graph(chart.vedic).value("SB_SUN_TOTAL"))
Path("natal.svg").write_text(render_vedic_svg(chart.vedic), encoding="utf-8")
Path("d9.svg").write_text(render_varga_chart(chart.vedic, "d9"), encoding="utf-8")
Path("singapore.pdf").write_bytes(report_pdf(chart.vedic, fictional=True))
```

## Command line

```sh
python -m twinsky_engine 1994-05-12T09:30 --lat 1.29 --lng 103.85 --gender female --summary
python -m twinsky_engine 1994-05-12T09:30 --lat 1.29 --lng 103.85 --gender female --dual > chart.json
python -m twinsky_engine 1994-05-12T09:30 --lat 1.29 --lng 103.85 --gender female --pdf chart.pdf
python -m twinsky_engine 1985-12-01T23:40 --lat 40.71 --lng -74.01 --gender male \
    --match 1994-05-12T09:30 --match-lat 1.29 --match-lng 103.85
```

Enter local civil time without an offset. You can supply an IANA `--timezone` or let the tool infer one from coordinates. The CLI writes the PDF to a new file and refuses to overwrite an existing one. **JSON and PDF output contain the birth time and coordinates.** Share only fictional cases in public issues.

## Calculation interfaces

| Need | Python interface |
|---|---|
| BaZi | `bazi_chart`, `bazi_supplement`, `render_bazi_chart` and the calendars in `twinsky_engine.bazi` |
| Jyotish | `vedic_chart` returns D1, 19 other vargas, houses, karakas, avasthas, yogas and three Vimshottari levels |
| Additional tables | `jhora_systems` adds panchanga, Arudhas, Pindas, Vaiseshikamsa, eleven more dashas and Kalachakra details |
| Strengths | `build_strength_graph` computes Shadbala, Ishta/Kashta, Bhava Bala and Vimsopaka separately from the base chart |
| Timing | `transit_snapshot` and `twinsky_engine.time_range.analyze_time_range` |
| Two charts | `ashtakoota` for two exact births, `pair_ashtakoota` for two bundles and `cross_chart_facts` for contacts between them |
| Drawings | `render_vedic_svg` and `render_varga_chart` produce SVG. `render_vedic_chart` includes HTML period cards. See also the [BaZi drawing](docs/sample-bazi.svg). |

The engine uses Skyfield and NASA JPL DE440. See [accuracy notes](docs/ACCURACY.md) and [third-party notices](THIRD_PARTY_NOTICES.md). JHora 8 is a comparison reference. The Moola ordering for tied signs is still experimental. The package runs offline after setup, without an account, hosted AI or Swiss Ephemeris.

## Local verification

```sh
python -m pip install -e '.[test]'
python -m twinsky_engine.fetch
python -m pytest -q
```

The suite uses fictional examples and checks the twenty diagrams and every printed subperiod date. Tests requiring DE440 are skipped if the excerpt is missing. The engine implements traditional calculations. Agreement between programs does not validate predictions.

[MIT](LICENSE) · © 2026 Dreamie Tech Limited
