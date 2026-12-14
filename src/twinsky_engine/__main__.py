"""Cast a BaZi or dual chart, compare two births or create a Jyotish PDF.

    python -m twinsky_engine 1994-05-12T09:30 --lat 1.29 --lng 103.85 --gender female --summary
    python -m twinsky_engine 1985-12-01T23:40 --lat 40.71 --lng -74.01 --gender male \\
        --match 1994-05-12T09:30 --match-lat 1.29 --match-lng 103.85
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from . import (ashtakoota, bazi_chart, birth, build_strength_graph, dual_chart,
               jhora_systems, report_pdf, vedic_chart)
from .timezone import resolve_timezone


def _json_value(obj):
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, (set, frozenset)):
        return sorted(obj)
    raise TypeError(f"Unsupported JSON value {type(obj).__name__}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m twinsky_engine", description=__doc__.split("\n")[0])
    parser.add_argument("when", help="local birth time, e.g. 1994-05-12T09:30")
    parser.add_argument("--lat", type=float, required=True)
    parser.add_argument("--lng", type=float, required=True)
    parser.add_argument("--timezone", help="IANA name; looked up from the place when omitted")
    parser.add_argument("--gender", required=True, choices=("female", "male"), help="sets the direction of BaZi luck pillars")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--pdf", type=Path, metavar="FILE", help="write an 11-page Jyotish PDF to a new file")
    modes.add_argument("--dual", action="store_true", help="emit BaZi, Jyotish, strengths and all 12 dasha systems")
    modes.add_argument("--summary", action="store_true", help="pillars and day master only")
    modes.add_argument("--match", metavar="WHEN", help="the other birth for Ashtakoota (this one is the groom if male)")
    parser.add_argument("--match-lat", type=float)
    parser.add_argument("--match-lng", type=float)
    parser.add_argument("--match-timezone")
    args = parser.parse_args()
    zone = args.timezone or resolve_timezone(args.lat, args.lng)
    value = birth(args.when, lat=args.lat, lng=args.lng, timezone=zone, gender=args.gender)
    if args.pdf:
        try:
            data = report_pdf(vedic_chart(value, timezone=zone))
            with args.pdf.open("xb") as target:
                target.write(data)
        except (ValueError, OSError, RuntimeError) as exc:
            parser.error(str(exc))
        print(args.pdf)
        return
    if args.dual:
        year = value.raw_datetime.year
        chart = dual_chart(value, timezone=zone, annual_years=(year, year+120))
        vedic = chart.vedic.to_dict()
        # Local filesystem paths are irrelevant to readers of an exported report.
        config = vedic["calculation_config"]
        config.pop("ephe_path", None)
        for section in ("astronomy_context", "calculation_metadata"):
            config[section].pop("ephemeris_path", None)
        graph = build_strength_graph(chart.vedic)
        output = {"timezone": zone, "bazi": chart.bazi.to_dict(), "vedic": vedic,
                  "jhora": jhora_systems(chart.vedic),
                  "strengths": {key: graph.value(key) for key in graph.aliases
                                if key.startswith(("SB_", "IK_", "VIM_", "BB_", "RASHMI_"))}}
    elif args.match:
        if args.match_lat is None or args.match_lng is None:
            parser.error("--match needs --match-lat and --match-lng")
        other_zone = args.match_timezone or resolve_timezone(args.match_lat, args.match_lng)
        other = birth(args.match, lat=args.match_lat, lng=args.match_lng, timezone=other_zone,
                      gender="female" if args.gender == "male" else "male")
        groom, bride = (value, other) if args.gender == "male" else (other, value)
        groom_zone, bride_zone = (zone, other_zone) if args.gender == "male" else (other_zone, zone)
        output = ashtakoota(groom, bride, groom_timezone=groom_zone, bride_timezone=bride_zone)
    else:
        four = bazi_chart(value)
        output = ({"timezone": zone, "pillars": four.pillars, "day_master": four.day_master} if args.summary
                  else {"timezone": zone, "bazi": four.to_dict()})
    print(json.dumps(output, ensure_ascii=False, indent=1, default=_json_value, allow_nan=False))


if __name__ == "__main__":
    main()
