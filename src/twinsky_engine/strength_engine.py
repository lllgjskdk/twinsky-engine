"""Independent opt-in strength facts; never mutates the canonical natal chart.

Reuse the frozen sixfold engine's validated inputs and unaffected arithmetic,
then rebuild changed children AND their dependants under a new profile identity.
"""
from copy import deepcopy
from hashlib import sha256
import json

from . import shadbala as sb
from .ids import GRAHAS, RASIS
from .classical_motion import jhora_cheshta
from .strength_methods import (JHORA_GENDER_THIRD, JHORA_NAISARGIKA, JHORA_VIMSOPAKA_SCHEMES, bhava_dig,
                               jhora_aspect_contributions, jhora_ayana, jhora_bhava_midpoints,
                               jhora_dig_reference, jhora_drekkana, jhora_natures, jhora_nathonnata,
                               jhora_paksha, jhora_vimsopaka, planet_phala, yuddha)
from .strength_profile import calculation_profile, capability_report, method_registry


def _hash(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


class StrengthFactGraph:
    """One chart/profile-bound DAG. Public serialization is detached and validated."""
    def __init__(self, profile, inputs):
        self.profile = deepcopy(profile)
        self.input_fingerprint = _hash({"profile": profile, "inputs": inputs})
        self.facts = {}
        self.aliases = {}
        self.methods = method_registry()

    def put(self, alias, family, subject, value, method, *, dependencies=(), inputs=None,
            unit="virupa", reason=None):
        if alias in self.aliases:
            raise ValueError("duplicate strength fact alias")
        record = self.methods[method]
        fid = alias + "." + self.input_fingerprint[:16]
        dependency_ids = [self.aliases[d] for d in dependencies]
        row = {"fact_id": fid, "fact_type": family, "subject": subject,
               "raw_value": value, "display_value": round(value, 2) if isinstance(value, (int, float)) else None,
               "unit": unit, "method_id": record["method_id"], "formula_version": record["method_version"],
               "calculation_profile_id": self.profile["profile_id"], "dependency_fact_ids": dependency_ids,
               "source_identity": {"source_id": record["source_id"], "location": record["source_location"]},
               "external_reference_status": record["external_reference_status"],
               "method_source_backed": record["source_backed"],
               "source_backed": not reason and record["source_backed"] and all(self.facts[d]["source_backed"] for d in dependency_ids),
               "production_enabled": False,
               "unavailable_reason": reason, "inputs": deepcopy(inputs or {})}
        _hash(row)  # reject NaN/Infinity or non-JSON inputs before mutating graph
        self.facts[fid] = row
        self.aliases[alias] = fid
        return fid

    def value(self, alias):
        return self.facts[self.aliases[alias]]["raw_value"]

    def validate(self):
        visiting, visited = set(), set()
        def visit(fid):
            if fid in visiting:
                raise ValueError("strength dependency cycle")
            if fid in visited:
                return
            if fid not in self.facts:
                raise ValueError("missing strength dependency")
            row = self.facts[fid]
            if row["fact_id"] != fid or row["calculation_profile_id"] != self.profile["profile_id"]:
                raise ValueError("mixed strength graph identity")
            visiting.add(fid)
            for parent in row["dependency_fact_ids"]:
                visit(parent)
            visiting.remove(fid)
            visited.add(fid)
        for fid in self.facts:
            visit(fid)
        _hash(self.facts)

    def to_dict(self):
        self.validate()
        return deepcopy({"graph_id": self.input_fingerprint, "profile": self.profile,
                         "aliases": self.aliases, "facts": self.facts, "capability": capability_report()})


def _sum(graph, aliases):
    values = [graph.value(alias) for alias in aliases]
    return None if any(v is None for v in values) else sum(values)


def build_strength_graph(chart, *, time_context=None, bhava_midpoints=None, bhava_method_id=None):
    """Automatic from canonical chart. Optional explicit geometry is debug-only.

Omitted time/geometry/motion are computed, never replaced by legacy strengths.
Every component follows JHora 8 (docs/JHORA_PARITY.md); Bhava midpoints default to
JHora's equal houses from the ascendant.
"""
    if (bhava_midpoints is None) != (bhava_method_id is None):
        raise ValueError("Bhava midpoint values and method identity must be supplied together")
    if bhava_midpoints is not None:
        if set(bhava_midpoints) != set(range(1, 13)) or any(type(k) is not int for k in bhava_midpoints):
            raise ValueError("all twelve explicit Bhava Madhyas required")
        if not isinstance(bhava_method_id, str) or not bhava_method_id.strip():
            raise ValueError("nonempty Bhava midpoint method required")
        for v in bhava_midpoints.values():
            sb._number(v, "Bhava Madhya", 0, 360)
    astronomy = chart.calculation_config["astronomy_context"]
    if time_context is None:
        from twinsky_engine._vendor.dashaflow.strength_time import strength_time_context
        time_context = strength_time_context(astronomy)
    # Frozen core engine validates canonical identity, birth precision, raw Swiss
    # fallback flags and seven Varga identities. Nothing is written back to chart.
    baseline = sb.calculate_shadbala(chart, method_id=sb.METHOD_ID, time_context=time_context)
    natal_profile = chart.calculation_config["calculation_profile"]
    astronomy = chart.calculation_config["astronomy_context"]
    geometry, geometry_reason = [], None
    if bhava_midpoints is None:
        bhava_midpoints = jhora_bhava_midpoints(astronomy["ascendant_longitude"])
        bhava_method_id = "jhora8_equal_house_from_lagna_v1"
        geometry = [{"house": h, "start": (mid - 15) % 360, "midpoint": mid, "end": (mid + 15) % 360,
                     "method_id": bhava_method_id} for h, mid in bhava_midpoints.items()]
    try:
        motion, motion_reason = jhora_cheshta(astronomy), None
    except (ValueError, KeyError):
        motion, motion_reason = {}, "METHOD_NOT_AVAILABLE_CLASSICAL_MOTION"
    raw = {p["planet"].lower(): p["sidereal_longitude"] for p in astronomy["grahas"]}
    tropical = {p["planet"].lower(): p["tropical_longitude"] for p in astronomy["grahas"]}
    profile = calculation_profile(natal_profile)
    # Canonical input IDs already exclude machine-specific ephemeris directory.
    canonical_inputs = sorted(baseline.input_facts)
    graph = StrengthFactGraph(profile, {"canonical_input_ids": canonical_inputs,
        "bhava_midpoints": bhava_midpoints, "bhava_method_id": bhava_method_id})
    graph.put("INPUT_CANONICAL", "input", "chart", None, "input", unit="input",
              inputs={"canonical_input_ids": canonical_inputs, "julian_day_ut": astronomy["julian_day_ut"],
                      "longitudes": raw, "tropical_longitudes": tropical,
                      "natal_fingerprint": natal_profile["fingerprint"],
                      "latitude": astronomy["latitude"], "longitude": astronomy["longitude"],
                      "ascendant_longitude": astronomy["ascendant_longitude"]})
    graph.put("INPUT_SOLAR", "input", "solar_time", None, "input", unit="input",
              dependencies=("INPUT_CANONICAL",), inputs=time_context)
    graph.put("INPUT_BHAVA", "input", "Bhava Madhyas", None, "input", unit="input",
              dependencies=("INPUT_CANONICAL",), inputs={"midpoints": bhava_midpoints, "method_id": bhava_method_id},
              reason=geometry_reason)
    for r in geometry:
        graph.put(f"BG_HOUSE{r['house']}", "bhava_geometry", f"house{r['house']}", r, "bhava_geometry",
                  dependencies=["INPUT_CANONICAL"], unit="degree")
    nature, nature_detail = jhora_natures(raw)
    ascendant = astronomy["ascendant_longitude"]
    natal_signs = {p: int(raw[p] // 30) for p in sb.CLASSICAL}
    # JHora uses its configured vargas inside Shadbala; with its defaults these are
    # exactly the vargas the chart displays.
    def varga_sign(division, planet):
        if division == "d1":
            return int(raw[planet] // 30)
        sign = chart.vargas.get(division, {}).get("grahas", {}).get(planet, {}).get("rasi")
        if sign not in RASIS:
            raise ValueError("missing Varga sign: "+division)
        return RASIS.index(sign)
    rows = {}
    jhora_detail = {}
    for p in sb.CLASSICAL:
        original = baseline.planets[p]
        all_facts = {**original.subcomponents, **original.components}
        values = rows[p] = {k: v.value_virupas for k, v in all_facts.items()}
        # JHora 8 component conventions (see method_registry): replace the Raman values.
        shadbala_vargas = {d: varga_sign(d, p) for d in sb.VARGAS}
        values["saptavargaja"], divisions = sb.saptavargaja_bala(p, raw[p], natal_signs, shadbala_vargas)
        values["drekkana"] = jhora_drekkana(p, shadbala_vargas["d1"], shadbala_vargas["d3"])
        dig_reference = jhora_dig_reference(ascendant)
        values["dig"] = sb.dig_bala(p, raw[p], ascendant, dig_reference)
        values["nathonnata"] = jhora_nathonnata(p, raw["sun"], ascendant)
        values["paksha"] = jhora_paksha(p, raw, nature)
        values["ayana"] = jhora_ayana(p, raw[p])
        contributions = jhora_aspect_contributions(p, raw[p], raw, nature)
        values["drik"] = sum(c["signed_virupa"] for c in contributions)
        values["naisargika"] = JHORA_NAISARGIKA[p]
        jhora_detail[p] = {
            "saptavargaja": {"divisions": divisions, "shadbala_varga_signs": shadbala_vargas,
                             "D1_relationship_signs": natal_signs},
            "drekkana": {"d1_sign": shadbala_vargas["d1"], "d3_sign": shadbala_vargas["d3"],
                         "rewarded_third": ("first", "second", "third")[JHORA_GENDER_THIRD[p]],
                         "final_virupa": values["drekkana"]},
            "dig": {"longitude": raw[p], "asc": ascendant, "equal_house_tenth_cusp": dig_reference},
            "nathonnata": {"sun_longitude": raw["sun"], "equal_house_fourth_cusp": (ascendant + 90) % 360},
            "paksha": {"moon_sun_distance": nature_detail["moon_sun_distance"], "benefic": nature[p],
                       "multiplier": 2 if p == "moon" else 1, "final_virupa": values["paksha"]},
            "ayana": {"sidereal_longitude": raw[p], "kranti_input_longitude": (raw[p] + 23) % 360,
                      "raw_kranti_degrees": sb.kranti_from_tropical((raw[p] + 23) % 360),
                      "polarity": "absolute" if p == "mercury" else "south" if p in {"moon", "saturn"} else "north",
                      "multiplier": 2 if p == "sun" else 1, "final_virupa": values["ayana"]},
            "drik": {"contributions": contributions, "nature": nature, **nature_detail},
            "naisargika": {"table": "JHora 8 printed natural strengths", "final_virupa": values["naisargika"]},
        }
        prefix = "SB_" + p.upper() + "_"
        for component in (*sb.STHANA, "dig", *sb.KALA[:-1], "cheshta", "naisargika", "drik"):
            f = all_facts[component]
            detail, reason = f.inputs, ";".join(f.unresolved_reasons) or None
            deps = ["INPUT_SOLAR" if component in sb.KALA else "INPUT_CANONICAL"]
            if component in jhora_detail[p]:
                detail, reason = jhora_detail[p][component], None
            elif component == "cheshta" and p in sb.MOVING:
                reason = motion_reason
                detail = motion.get(p, {"proxy_or_legacy_used": False})
                values[component] = detail.get("virupa")
            elif component == "cheshta":
                # JHora prints a Sun/Moon Cheshta but leaves it out of the total.
                detail = {**detail, "jhora_display_cheshta": motion.get(p, {}).get("virupa"),
                          "counted_in_total": False}
            method_key = "total" if component == "cheshta" and p not in sb.MOVING else component
            graph.put(prefix+component.upper(), "shadbala", p, values[component], method_key,
                      dependencies=deps, inputs=detail, reason=reason)
        dependencies = [prefix+c.upper() for c in sb.STHANA]
        graph.put(prefix+"STHANA", "shadbala", p, _sum(graph, dependencies), "sthana", dependencies=dependencies)
    war = yuddha(raw, rows)
    for p in sb.CLASSICAL:
        prefix = "SB_"+p.upper()+"_"
        # JHora 8 printed Yuddha 0 in every observed chart, including three
        # Jupiter-Saturn conjunctions within 1 degree; the classical pairs stay as detail.
        graph.put(prefix+"YUDDHA", "shadbala", p, 0.0, "yuddha", dependencies=["INPUT_CANONICAL"],
                  inputs={"jhora_displayed": 0.0, "classical_pairs": war[p]["pairs"]})
        deps = [prefix+k.upper() for k in sb.KALA]
        graph.put(prefix+"KALA", "shadbala", p, _sum(graph, deps), "kala", dependencies=deps)
        deps = [prefix+k.upper() for k in sb.SIX]
        total = _sum(graph, deps)
        graph.put(prefix+"TOTAL", "shadbala", p, total, "total", dependencies=deps,
                  reason="one_or_more_components_unavailable" if total is None else None)
        required = dict(zip(sb.CLASSICAL, (5, 6, 5, 7, 6.5, 5.5, 5)))[p]
        for name, value, unit in (("TOTAL_RUPA", None if total is None else total/60, "rupa"),
                                   ("REQUIRED_RUPA", required, "rupa"),
                                   ("STRENGTH_PERCENT", None if total is None else total/60/required*100, "percent")):
            graph.put(prefix+name, "shadbala", p, value, "total", dependencies=[prefix+"TOTAL"], unit=unit)
        # Luminary Phala motion is a different primitive from zero additional
        # Cheshta in Shadbala totals. Do not reuse the latter as physical motion.
        if p in {"sun", "moon"}:
            motion_arc = motion.get(p, {}).get("reduced_kendra")
        else:
            cheshta = graph.value(prefix+"CHESHTA")
            motion_arc = None if cheshta is None else cheshta*3
        for method_key, label in (("phala", "IK"), ("rashmi", "RASHMI")):
            result = planet_phala(graph.value(prefix+"UCHCHA"), motion_arc,
                                  method=graph.methods[method_key]["method_id"])
            for field in ("uchcha_rashmi", "cheshta_rashmi", "subha_rashmi", "asubha_rashmi", "ishta", "kashta"):
                if field not in result and field not in {"ishta", "kashta"}:
                    continue
                graph.put(f"{label}_{p.upper()}_{field.upper()}", "phala", p, result.get(field), method_key,
                    dependencies=[prefix+"UCHCHA", "INPUT_CANONICAL"] if p not in sb.MOVING else [prefix+"UCHCHA", prefix+"CHESHTA"],
                    inputs=result, unit="rashmi" if "rashmi" in field else "phala", reason=result.get("reason"))
    for h in range(1, 13):
        prefix = f"BB_HOUSE{h}_"
        mid = None if bhava_midpoints is None else bhava_midpoints[h]
        lord = None if mid is None else sb.LORDS[int(mid//30)]
        dig = None if mid is None else bhava_dig(h, mid)
        contributions = [] if mid is None else jhora_aspect_contributions(f"house{h}", mid, raw, nature, bhava=True)
        for key, value, deps in (
            ("LORD", None if lord is None else graph.value("SB_"+lord.upper()+"_TOTAL"),
             ["INPUT_BHAVA"] if lord is None else ["INPUT_BHAVA", "SB_"+lord.upper()+"_TOTAL"]),
            ("DIG", None if dig is None else dig["virupa"], ["INPUT_BHAVA"]),
            ("DRIG", None if mid is None else sum(c["signed_virupa"] for c in contributions), ["INPUT_BHAVA", "INPUT_CANONICAL"]),
        ):
            if geometry:
                deps = [*deps, f"BG_HOUSE{h}"]
            graph.put(prefix+key, "bhava", f"house{h}", value, "bhava", dependencies=deps,
                      inputs={"house": h, "lord": lord, "midpoint": mid, "midpoint_method": bhava_method_id,
                              "dig": dig, "contributions": contributions if key == "DRIG" else []},
                      reason="midpoint_or_lord_strength_unavailable" if value is None else None)
        deps = [prefix+k for k in ("LORD", "DIG", "DRIG")]
        total = _sum(graph, deps)
        graph.put(prefix+"TOTAL", "bhava", f"house{h}", total, "bhava", dependencies=deps)
        graph.put(prefix+"TOTAL_RUPA", "bhava", f"house{h}", None if total is None else total/60,
                  "bhava", dependencies=[prefix+"TOTAL"], unit="rupa")
    divisions = sorted({d for scheme in JHORA_VIMSOPAKA_SCHEMES.values() for d in scheme}, key=lambda d: int(d[1:]))
    for d in divisions:
        data, expected = chart.vargas.get(d, {}), natal_profile["varga_methods"].get(d, {})
        if d != "d1" and (data.get("method_id") != expected.get("method_id")
                          or data.get("formula_version") != expected.get("formula_version")):
            raise ValueError("Vimsopaka Varga profile mismatch: "+d)
    varga_signs = {d: {g: varga_sign(d, g) for g in GRAHAS} for d in divisions}
    for p in GRAHAS:
        for scheme in JHORA_VIMSOPAKA_SCHEMES:
            result = jhora_vimsopaka(p, scheme, varga_signs)
            prefix = f"VIM_{p.upper()}_{scheme.upper()}_"
            deps = []
            for row in result["contributions"]:
                alias = prefix+row["varga"].upper()
                graph.put(alias, "vimsopaka", p, row["contribution"], "vimsopaka",
                          dependencies=["INPUT_CANONICAL"], inputs=row, unit="point")
                deps.append(alias)
            graph.put(prefix+"TOTAL", "vimsopaka", p, result["total"], "vimsopaka",
                      dependencies=deps or ["INPUT_CANONICAL"], inputs={"scheme": scheme}, unit="point", reason=result.get("reason"))
            graph.put(prefix+"PERCENT", "vimsopaka", p, result["percent"], "vimsopaka",
                      dependencies=[prefix+"TOTAL"], unit="percent", reason=result.get("reason"))
    graph.validate()
    return graph


def strength_from_birth(birth, config):
    """Explicit additive API: BirthInput -> canonical cast -> validated Fact DAG."""
    from .vedic import cast
    return build_strength_graph(cast(birth, config))
