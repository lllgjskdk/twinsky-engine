# Comparing the Jyotish report with JHora 8

[Sample report](../examples/fictional-jyotish.pdf) · [Generator](../src/twinsky_engine/pdf.py) · [Rebuild the sample](../examples/jyotish_report.py)

The eleven pages use an original TwinSky layout. JHora 8 provides a numerical reference. Neither JHora nor a PDF from another program is required to generate this report. The sample uses a fictional local time in Singapore, 1994-05-12 at 09:30, latitude 1.29°, longitude 103.85°. The comparison focuses on calculated values. The order of the tables and pagination differ from JHora.

## Report map / 页码与内容

| Page | Calculations | 中文 |
|---|---|---|
| 1 | Panchanga, lagna and graha positions, karakas, D1 and D9, avasthas | 五支历、上升与九曜、星宿、征象星、本命盘、九分盘和星体状态 |
| 2 | Ashtakavarga including the ascendant, Pindas, Shadbala, Ishta/Kashta, Bhava Bala, four Vimsopaka schemes and Vaiseshikamsa | 八分图、减除值、六力、吉凶力、宫力、四组分盘权重和得位计数 |
| 3 | Vimshottari and Tribhagi | 主运期与三分法 |
| 4 | Ashtottari and Yogini | 两套行星运 |
| 5 | Kalachakra and Narayana | 含 Deha、Jiva、方向和寿数参数 |
| 6 | Lagna Kendradi and Shoola | 星座运 |
| 7 | Niryana Shoola and Drig | 星座运 |
| 8 | Sudasa and Moola | Sree Lagna 起运与 Moola 行星运 |
| 9 | D2, D3, D4, D5, D6, D7 | 六张分盘 |
| 10 | D8, D10, D11, D12, D16, D20 | 六张分盘 |
| 11 | D24, D27, D30, D40, D45, D60 | 六张分盘 |

Each dasha row gives the major lord and each subperiod's lord and local start date, in order. The first subperiod starts the major period. Vimshottari's third level is accessible through the Python object and the dual JSON. The 20 diagrams use fixed South Indian sign positions, H1 for the ascendant house and rust labels for Arudhas. An exact birth time is required. Missing sections, for example when sunrise cannot be computed, stop PDF generation.

## Reproducing the settings

- The default calculation uses a True Citra sidereal zodiac, true nodes, eight Chara Karakas, whole-sign houses and `jhora8_default_v1` for vargas. For the reference installation with mean nodes and traditional divisional methods, set `node_type="mean_node"` and `varga_profile="jhora8_traditional_v1"` on `VedicEngineConfig`. The additional systems have separate settings in `jhora.common.ChartInputs`.
- JPL DE440 is read locally. The ascendant includes nutation in longitude. The BaZi longitude correction does not change the Jyotish birth instant. `vedic_chart` checks the offset against the supplied time zone.
- The year for Vimshottari and Tribhagi follows the return of sidereal solar longitude. Other systems default to tropical solar years. Vimshottari uses the local civil time zone for each boundary. Additional systems use the UTC offset at birth.
- Shadbala totals use unrounded components. The luminaries have no Cheshta contribution to the total. Rounded rows need not sum exactly. Look up a field using `graph.value("SB_SUN_TOTAL")` and its provenance using `graph.facts[graph.aliases["SB_SUN_TOTAL"]]` on the result of `build_strength_graph`.

## Checks and known differences / 验证范围与差异

Local regressions use 16 private reference exports from two JHora installations. Eleven contain the complete additional systems. The original birth records, reports, evaluation files and their derived fixtures stay private. Public tests use fictional records only. The path in the calculation profile's reference label identifies the original validation set and is not a required local file.

- The checks compare the ascendant and nine grahas within one arcsecond, placements across all 20 charts, Karakas, Ashtakavarga, planetary states, strength tables and period dates.
- One Moola case orders a tied group differently. The private suite tracks this as a strict expected failure. The implementation remains available for comparison. Treat tie order as experimental.
- Tiny differences in lunar longitude or forecast ΔT can move a boundary across midnight. The additional dasha comparison allows up to 15 minutes around midnight for Sudasa, five minutes for Kalachakra and one to five minutes for the others.
- Rare year names and some higher Vaiseshikamsa designations lack independent comparison. Matching a set of exported numbers establishes limited computational agreement.

默认采用 True Citra、真交点、八征象星、整宫制及 JHora 8 默认分盘规则。八字的经度校正不会改变印占的出生瞬间。对照覆盖两套设置下的 16 份非公开导出，其中 11 份含完整附加系统。样张使用虚构命例，报告表格与页序由 TwinSky 独立设计。

已知一份对照盘的 Moola 并列排序存在差异。接近午夜的运期边界也可能因月亮黄经或 ΔT 的细微变化相差一个日历日。部分罕见名称仍缺参照。程序间的数值对照不验证命理解读或预测。
