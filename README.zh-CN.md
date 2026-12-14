<p align="center">
  <a href="https://twinsky-ai.com/?utm_source=github&utm_medium=readme_zh&utm_campaign=engine"><img src="docs/twinsky-banner.png" alt="TwinSky：同一个时刻，两套命运坐标" width="100%"></a>
</p>

<p align="center">
  <a href="https://twinsky-ai.com/?utm_source=github&utm_medium=readme_zh&utm_campaign=engine"><img src="https://img.shields.io/badge/%E5%85%8D%E8%B4%B9%E6%8E%92%E7%9B%98-twinsky--ai.com-111111?style=flat-square" alt="免费排盘"></a>
  <a href="https://github.com/lllgjskdk/twinsky-engine/actions/workflows/tests.yml"><img src="https://github.com/lllgjskdk/twinsky-engine/actions/workflows/tests.yml/badge.svg" alt="tests"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-111111?style=flat-square" alt="MIT"></a>
</p>

# TwinSky Engine

**同一个出生时刻，在本地排出八字和印度占星双盘。** 支持含本命盘在内的 20 张盘、12 套运期、六力与宫力、双人合盘、36 分合婚和 11 页印占 PDF。

[English](README.md) · [虚构命例的 11 页样张](examples/fictional-jyotish.pdf) · [计算口径和已知差异](docs/JHORA_PARITY.md) · [在线排盘](https://twinsky-ai.com/?utm_source=github&utm_medium=readme_zh&utm_campaign=engine)

## 本地运行

使用 Python 3.11 或更高版本。在虚拟环境中进入仓库根目录，执行以下命令。

```sh
python -m pip install '.[pdf]'
python -m twinsky_engine.fetch
python examples/jyotish_report.py
```

最后一条命令会用虚构命例重新生成仓库里的 PDF 样张。印占和合婚首次使用前需下载约 83 MB 的 NASA JPL DE440 星历节选。下载工具会校验 SHA-256，默认目录为 `~/.twinsky-engine`，可用 `TWINSKY_EPHE_PATH` 指定。只算八字可跳过星历下载。无需生成 PDF 时可用 `python -m pip install .` 安装。

```python
from pathlib import Path
from twinsky_engine import (
    birth, dual_chart, jhora_systems, build_strength_graph,
    render_vedic_svg, render_varga_chart, report_pdf,
)

zone = "Asia/Singapore"
value = birth("1994-05-12T09:30", lat=1.29, lng=103.85, gender="female", timezone=zone)
chart = dual_chart(value, timezone=zone, annual_years=(2025, 2035))
print(chart.bazi.pillars)              # 甲戌 己巳 戊戌 丙辰
print(chart.vedic.lagna_rasi)         # gemini
print(chart.vedic.vargas["d9"]["lagna"]["rasi"])  # libra
print(jhora_systems(chart.vedic)["panchanga"])
print(build_strength_graph(chart.vedic).value("SB_SUN_TOTAL"))
Path("natal.svg").write_text(render_vedic_svg(chart.vedic, language="zh-CN"), encoding="utf-8")
Path("d9.svg").write_text(render_varga_chart(chart.vedic, "d9", language="zh-CN"), encoding="utf-8")
Path("singapore.pdf").write_bytes(report_pdf(chart.vedic, fictional=True))
```

## 命令行

```sh
python -m twinsky_engine 1994-05-12T09:30 --lat 1.29 --lng 103.85 --gender female --summary
python -m twinsky_engine 1994-05-12T09:30 --lat 1.29 --lng 103.85 --gender female --dual > chart.json
python -m twinsky_engine 1994-05-12T09:30 --lat 1.29 --lng 103.85 --gender female --pdf chart.pdf
python -m twinsky_engine 1985-12-01T23:40 --lat 40.71 --lng -74.01 --gender male \
    --match 1994-05-12T09:30 --match-lat 1.29 --match-lng 103.85
```

输入出生地当地钟表时间，不加 UTC 偏移。可用 `--timezone` 明确指定 IANA 时区，省略时按坐标离线推算。命令行生成 PDF 时会拒绝覆盖已有文件。**JSON 和 PDF 包含出生时间与经纬度，公开交流请使用虚构命例。**

## 计算范围

| 功能 | 接口和内容 |
|---|---|
| 八字 | `bazi_chart` 提供四柱、藏干、十神、司令、格局、起运、大运、小运。用 `annual_years` 指定含首尾的流年区间。流月、流日见 `twinsky_engine.bazi` |
| 八字补充 | `bazi_supplement` 提供纳音、长生、旬空、神煞和查表依据 |
| 印占 | `vedic_chart` 返回 D1、另外 19 张分盘、宫位、宫主、星宿、Karaka、Avastha、Yoga 和 Vimshottari 三级运期 |
| 附加系统 | `jhora_systems` 提供五支历、Arudha、Pinda、Vaiseshikamsa、其余 11 套运期和 Kalachakra 参数 |
| 力量 | `build_strength_graph` 单独返回六力、Ishta/Kashta、宫力和四组 Vimsopaka，可查分项和公式 |
| 时间 | `transit_snapshot` 计算行运，`twinsky_engine.time_range.analyze_time_range` 比较出生时段内的稳定项和变化 |
| 合盘 | `ashtakoota` 按精确出生时刻计算 36 分合婚。`pair_ashtakoota` 接收双方双盘，`cross_chart_facts` 计算跨盘关系 |
| 绘图 | `render_bazi_chart`、`render_vedic_svg` 和 `render_varga_chart` 绘制盘面。`render_vedic_chart` 另附 HTML 运期卡片 |

报告使用英文和梵文转写，采用 TwinSky 独立版式。JHora 8 用于数值对照。Moola 运期在部分并列情形下仍有排序差异。程序间计算一致不能证明预测有效。计算不需要账号、AI 服务或 Swiss Ephemeris。

## 测试

```sh
python -m pip install -e '.[test]'
python -m twinsky_engine.fetch
python -m pytest -q
```

没有星历时，相关测试会跳过。公开测试使用虚构命例，覆盖 20 张盘和样张中每个小运的起始日期。

[MIT 许可](LICENSE) · [第三方说明](THIRD_PARTY_NOTICES.md) · © 2026 Dreamie Tech Limited
