"""Versioned classical Yoga: formation and qualification, never interpretation.

Independent implementation of the source contracts in docs/research/yoga_engine_survey.md.
No external Yoga code, ephemeris call, varga computation or strength calculator.
"""
from dataclasses import asdict, dataclass
from itertools import combinations, product
import json

from . import ids
from .schema import ChartFact, System, VedicChart
from .yoga_atoms import (CLASSICAL, NON_LUMINARIES, KENDRAS, DUSTHANAS,
                         YogaAtoms, house_id, planet_id, relation_id)

ENGINE_VERSION = "classical-yoga-1.0.0"
PVR = "https://www.vedicastrologer.org/articles/vedic_astro_textbook.pdf"
PD = "https://www.wisdomlib.org/uploads/ocr/essays/phaladeepika/phaladeepika-2nd-ed-1950-by-v-subrahmanya-sastri-text.pdf"


@dataclass(frozen=True)
class YogaDefinition:
    yoga_id: str
    canonical_name: str
    aliases: tuple[str, ...]
    tradition: str
    category: str
    rule_version: str
    source_refs: tuple[str, ...]
    formation_conditions: tuple[str, ...]
    qualification_rules: tuple[str, ...]
    cancellation_rules: tuple[str, ...]
    relevant_domains: tuple[str, ...]
    family: str
    parameters: tuple = ()


@dataclass(frozen=True)
class YogaCondition:
    condition_id: str
    passed: bool | None
    detail: str
    evidence_fact_ids: tuple[str, ...]


@dataclass(frozen=True)
class YogaResult:
    yoga_id: str
    instance_id: str
    canonical_name: str
    tradition: str
    rule_version: str
    source_refs: tuple[str, ...]
    status: str
    formation: bool | None
    qualified: bool | None
    participants: tuple[str, ...]
    houses_involved: tuple[int, ...]
    signs_involved: tuple[str, ...]
    evidence_fact_ids: tuple[str, ...]
    conditions: dict[str, tuple[YogaCondition, ...]]
    qualifications_checked: tuple[YogaCondition, ...]
    strengthening_factors: tuple[YogaCondition, ...]
    weakening_factors: tuple[YogaCondition, ...]
    cancellations_checked: tuple[YogaCondition, ...]
    cancellations_present: tuple[YogaCondition, ...]
    calculation_profile_id: str | None
    relevant_domains: tuple[str, ...]

    def to_dict(self):
        # JSON-native, detached and canonical even under different PYTHONHASHSEED.
        return json.loads(json.dumps(asdict(self), sort_keys=True, allow_nan=False))


def _definitions():
    result = []

    def add(key, name, family, parameters, formation, source, domains,
            qualification=("record_inherited_dignity_and_combustion",), cancellation=(), aliases=()):
        result.append(YogaDefinition(key + "_v1", name, aliases,
                      "Phaladeepika-Sastri-1950" if source.startswith("PD") else "Parashari-PVR-2000",
                      family, "1.0.0", (source,), (formation,), qualification, cancellation,
                      domains, family, parameters))

    # Eleven *house-pair* instances of one classical family, not eleven new traditions.
    pairs = sorted({tuple(sorted((k, t))) for k, t in product(KENDRAS, (1, 5, 9)) if k != t})
    for a, b in pairs:
        name = "Dharma-Karmadhipati" if (a, b) == (9, 10) else "Raja lord association"
        add(f"raja_{a}_{b}_pvr", name, "raja", (a, b),
            "Distinct kendra/trikona lords in same-sign conjunction, direct exchange or mutual graha aspect",
            "PVR2000 §11.7.1–2 pp.133–135 " + PVR, ("agency", "career"))
    for a, b in combinations((2, 5, 9, 11), 2):
        add(f"dhana_{a}_{b}_association", "Dhana lord association", "dhana", (a, b),
            "Distinct wealth-house lords in conjunction/exchange/mutual aspect; declared structural operationalization",
            "PVR2000 §11.9 + sambandha definition §11.7.1 " + PVR, ("resources",))
    for p, name in (("mars", "Ruchaka"), ("mercury", "Bhadra"), ("jupiter", "Hamsa"),
                    ("venus", "Malavya"), ("saturn", "Shasha")):
        add(name.lower() + "_lagna", name, "mahapurusha", (p,),
            "Own/exalted placement in a Lagna kendra; D1 only",
            "PD1950 VI.1; PVR2000 §11.4 " + PD, ("agency", "capabilities"),
            aliases=("Sasa", "Sasha") if p == "saturn" else ())
    for p in CLASSICAL:
        add(f"neecha_bhanga_{p}_pd", "Neecha Bhanga", "neecha_bhanga", (p,),
            "Natal debility AND adopted dispositor/exaltation-sign-lord kendra or dispositor aspect clause",
            "PD1950 VII.26–29 (main translation, not VII.26 footnote variant) " + PD,
            ("qualification",), qualification=())
        add(f"neecha_bhanga_raja_{p}_pd28", "Neecha Bhanga Raja (aspected auspicious-house variant)",
            "neecha_raja", (p,), "Natal debility + dispositor aspect + placement outside houses 6/8/12",
            "PD1950 VII.28 specific enhanced branch; not exhaustive of NBR traditions " + PD,
            ("agency", "career"))
    for h, name in ((6, "Harsha"), (8, "Sarala"), (12, "Vimala")):
        add(name.lower() + "_pd_lord", name, "viparita", (h,),
            "Lord of the specified dusthana occupies 6/8/12, including its own house",
            "PD1950 VI.57 lord-placement branch; VI.63/65/69 " + PD, ("adversity",),
            qualification=("record_inherited_dignity_and_combustion", "not_UK_isolation_variant"))
    add("gaja_kesari_pvr", "Gaja Kesari", "gaja_kesari", (), "Jupiter in Moon-relative kendra",
        "PVR2000 §11.6 pp.124–125 " + PVR, ("learning", "support"),
        qualification=("benefic_support_classical_seven_v1",),
        cancellation=("jupiter_debilitated", "jupiter_combust", "jupiter_enemy_sign", "no_benefic_support"))
    add("adhi_trio_pvr", "Adhi", "adhi", (), "Mercury, Jupiter and Venus each in 6/7/8 from Moon",
        "PVR2000 §11.3.6 definition (not inconsistent printed example) " + PVR, ("support", "agency"),
        qualification=("record_inherited_dignity_and_combustion", "mercury_conditional_benefic_classical_seven_v1"))
    for family, anchor, specs in (
        ("lunar", "moon", (("sunapha", (2,)), ("anapha", (12,)), ("durudhara", (2, 12)))),
        ("solar", "sun", (("vesi", (2,)), ("vasi", (12,)), ("ubhayachari", (2, 12))))):
        for name, offsets in specs:
            add(name + "_pvr", name.title(), family, (anchor, *offsets),
                "Each specified flank has a classical non-luminary; independent non-exclusive predicates",
                f"PVR2000 §{'11.3.1–3' if anchor == 'moon' else '11.2.1–3'} " + PVR, ("support",))
    add("kemadruma_pvr_seven", "Kemadruma", "kemadruma", (),
        "No classical non-luminary in Moon-relative 2/12",
        "PVR2000 §11.3.4; classical-seven convention " + PVR, ("support",), qualification=(),
        cancellation=("moon_has_non_luminary_companion", "non_moon_classical_planet_in_lagna_kendra"))
    for name in ("maha", "khala", "dainya"):
        add(f"parivartana_{name}_pd", name.title() + " Parivartana", "parivartana", (name,),
            "Direct occupied-sign exchange: dusthana first, else house 3, else other houses",
            "PD1950 VI.32–34 " + PD, ("house_linkage",), qualification=())
    return tuple(sorted(result, key=lambda d: d.yoga_id))


YOGA_DEFINITIONS = _definitions()


def _all(values):
    values = tuple(values)
    return False if False in values else (None if None in values else True)


class _Evaluation:
    def __init__(self, definition, atoms):
        self.d, self.a = definition, atoms
        self.formation, self.qualification, self.cancellation, self.alternatives = [], [], [], []
        self.strong, self.weak = [], []
        self.participants, self.houses = set(), set()

    def check(self, code, passed, detail, refs, *, layer="formation"):
        condition = YogaCondition(code, passed, detail, tuple(sorted(set(refs))))
        getattr(self, layer).append(condition)
        return passed

    def planet(self, p):
        self.participants.add(p)
        self.houses.add(self.a.planets[p]["house"])
        return self.a.planets[p]

    def lord(self, h):
        p = self.a.houses[h]["lord"]
        self.houses.add(h)
        self.planet(p)
        self.check(f"lord_{h}", True, f"{p} rules house {h} and occupies house {self.a.planets[p]['house']}",
                   (house_id(h), planet_id(p)))
        return p

    def dignity_modifiers(self):
        # Qualitative observations only; no retrograde-strength inference or numeric score.
        targets = self.participants
        if self.d.family == "neecha_raja":
            p = self.d.parameters[0]
            # Moon/exaltation lord remain evidence for alternative NB clauses,
            # not efficacy participants in the specific dispositor-aspect branch.
            targets = {p, self.a.sign_lords[self.a.planets[p]["rasi"]]}
        elif self.d.family == "adhi":
            targets = {"mercury", "jupiter", "venus"}
        for p in sorted(targets):
            d = self.a.planets[p]
            dignity = d["dignity"]
            known = dignity in {"exalted", "own_sign", "mooltrikona", "great_friend", "friend",
                                "neutral", "enemy", "great_enemy", "debilitated"}
            weak = dignity in ("debilitated", "enemy", "great_enemy")
            # Debility is the premise whose cancellation was explicitly established,
            # not a second veto on the particular PD VII.28 Raja qualification.
            if self.d.family == "neecha_raja" and p == self.d.parameters[0] and dignity == "debilitated":
                weak = False
            self.check(p + "_dignity", not weak if known else None,
                       f"{p}: inherited dignity={dignity}; does not erase geometry",
                       (planet_id(p),), layer="qualification")
            q = self.qualification[-1]
            if weak:
                self.weak.append(q)
            elif dignity in ("exalted", "own_sign", "mooltrikona"):
                self.strong.append(q)
            combust = d["combust"]
            self.check(p + "_combustion", not combust if isinstance(combust, bool) else None,
                       f"{p}: inherited combustion={combust}; not recomputed by Yoga",
                       (planet_id(p),), layer="qualification")
            if combust is True:
                self.weak.append(self.qualification[-1])

    def finish(self, instance=""):
        formation = _all(c.passed for c in self.formation)
        cancelled = any(c.passed is True for c in self.cancellation)
        complete = all(c.passed is not None for c in (*self.qualification, *self.cancellation))
        qualified = _all(c.passed for c in self.qualification) if complete else None
        if formation is False:
            status, qualified = "not_formed", None
        elif formation is None:
            status, qualified = "unresolved", None
        elif cancelled:
            status, qualified = "formed_cancelled", False
        elif not complete:
            status = "unresolved"
        elif qualified is False:
            status = "formed_modified"
        else:
            status = "formed"
        ordered = lambda cs: tuple(sorted(cs, key=lambda c: c.condition_id))
        checks = (*self.formation, *self.qualification, *self.cancellation, *self.alternatives)
        refs = tuple(sorted({r for c in checks for r in c.evidence_fact_ids}))
        return YogaResult(self.d.yoga_id, self.d.yoga_id + ("." + instance if instance else ""),
                          self.d.canonical_name, self.d.tradition, self.d.rule_version, self.d.source_refs,
                          status, formation, qualified, tuple(sorted(self.participants)), tuple(sorted(self.houses)),
                          tuple(sorted({self.a.planets[p]["rasi"] for p in self.participants})), refs,
                          {"passed": ordered(c for c in self.formation if c.passed is True),
                           "failed": ordered(c for c in self.formation if c.passed is False),
                           "unresolved": ordered(c for c in self.formation if c.passed is None),
                           "alternatives_checked": ordered(self.alternatives)},
                          ordered(self.qualification), ordered(self.strong), ordered(self.weak),
                          ordered(self.cancellation), ordered(c for c in self.cancellation if c.passed is True),
                          self.a.profile_id, self.d.relevant_domains)


def _bhanga_checks(e, p):
    from twinsky_engine._vendor.dashaflow.constants import EXALTATION
    a = e.a
    d = e.planet(p)
    debility = d["dignity"] == "debilitated" if d["dignity"] is not None else None
    e.check("natal_debility", debility, f"{p}: natal dignity={d['dignity']}; original dignity is not overwritten", (planet_id(p),))
    dispositor = a.sign_lords[d["rasi"]]
    exaltation_sign = EXALTATION[p.title()][0].lower()
    exaltation_lord = a.sign_lords[exaltation_sign]
    for other in (dispositor, exaltation_lord, "moon"):
        e.planet(other)
    disp_house = next(h for h, v in a.houses.items() if v["rasi"] == d["rasi"])
    exalt_house = next(h for h, v in a.houses.items() if v["rasi"] == exaltation_sign)
    refs = (house_id(disp_house), house_id(exalt_house), planet_id(p), planet_id(dispositor),
            planet_id(exaltation_lord), planet_id("moon"), "fact.vedic.d1.lagna")
    clauses = (
        ("dispositor_lagna_kendra", a.planets[dispositor]["house"] in KENDRAS),
        ("dispositor_moon_kendra", a.relative_house(dispositor, "moon") in KENDRAS),
        ("exaltation_sign_lord_lagna_kendra", a.planets[exaltation_lord]["house"] in KENDRAS),
        ("exaltation_sign_lord_moon_kendra", a.relative_house(exaltation_lord, "moon") in KENDRAS),
        ("dispositor_exaltation_lord_mutual_kendra", a.relative_house(dispositor, exaltation_lord) in KENDRAS),
        ("dispositor_aspects_debilitated", a.relation(dispositor, p).a_aspects_b),
    )
    # Alternatives are traced individually as qualifications of the cancellation,
    # not AND-ed as formation requirements. False alternative is not a weakening.
    for key, value in clauses:
        e.check(key, value, f"PD cancellation alternative: {key}={value}",
                (*refs, *a.relation_refs(dispositor, p)), layer="alternatives")
    e.check("bhanga_clause_any", any(value for _, value in clauses),
            f"PD VII.26–29: dispositor={dispositor}; exaltation-sign lord={exaltation_lord}; ANY alternatives_checked",
            (*refs, *a.relation_refs(dispositor, p)))
    return clauses, dispositor


def _evaluate(d, a):
    e = _Evaluation(d, a)
    f = d.family
    if f in ("raja", "dhana"):
        p, q = (e.lord(h) for h in d.parameters)
        e.check("distinct_lords", p != q, f"Participants {p}/{q}; self-connections excluded", (planet_id(p), planet_id(q)))
        e.check("sambandha", a.relation(p, q).connected,
                f"{p}/{q}: conjunction, direct exchange or MUTUAL graha aspect required", a.relation_refs(p, q))
    elif f == "mahapurusha":
        p = d.parameters[0]
        pd = e.planet(p)
        e.check("lagna_kendra", pd["house"] in KENDRAS, f"{p} occupies Lagna-relative house {pd['house']}",
                (planet_id(p), "fact.vedic.d1.lagna"))
        e.check("own_or_exaltation", pd["dignity"] in ("exalted", "own_sign", "mooltrikona") if pd["dignity"] else None,
                f"{p} dignity={pd['dignity']}", (planet_id(p),))
    elif f in ("neecha_bhanga", "neecha_raja"):
        p = d.parameters[0]
        clauses, dispositor = _bhanga_checks(e, p)
        if f == "neecha_raja":
            e.check("pd28_dispositor_aspect", dict(clauses)["dispositor_aspects_debilitated"],
                    "Separate VII.28 branch requires dispositor graha aspect, not just any NB clause",
                    a.relation_refs(dispositor, p))
            e.check("pd28_auspicious_house", a.planets[p]["house"] not in DUSTHANAS,
                    f"VII.28 enhanced branch: {p} house={a.planets[p]['house']} must be outside 6/8/12",
                    (planet_id(p),))
    elif f == "viparita":
        p = e.lord(d.parameters[0])
        e.check("dusthana_placement", a.planets[p]["house"] in DUSTHANAS,
                f"PD VI.57 lord-placement branch: {p} in house {a.planets[p]['house']}; own dusthana included; no UK isolation rule",
                (planet_id(p),))
    elif f == "gaja_kesari":
        e.planet("jupiter")
        e.planet("moon")
        e.check("jupiter_moon_kendra", a.relative_house("jupiter", "moon") in KENDRAS,
                f"Jupiter occupies {a.relative_house('jupiter', 'moon')} from Moon", (planet_id("jupiter"), planet_id("moon")))
        supporters, refs = a.benefic_support("jupiter")
        for p in supporters:
            e.planet(p)
        e.check("no_benefic_support", not supporters, "PVR strict qualifier: another benefic must conjoin/aspect Jupiter", refs, layer="cancellation")
        jd = a.planets["jupiter"]
        for code, present in (("jupiter_debilitated", jd["dignity"] == "debilitated" if jd["dignity"] else None),
                              ("jupiter_enemy_sign", jd["dignity"] in ("enemy", "great_enemy") if jd["dignity"] else None),
                              ("jupiter_combust", jd["combust"] if isinstance(jd["combust"], bool) else None)):
            e.check(code, present, "PVR required qualification; geometry retained even when disqualified",
                    (planet_id("jupiter"),), layer="cancellation")
    elif f == "adhi":
        e.planet("moon")
        for p in ("mercury", "jupiter", "venus"):
            e.planet(p)
            relative = a.relative_house(p, "moon")
            e.check(p + "_in_678", relative in (6, 7, 8), f"{p} occupies {relative} from Moon; all three required",
                    (planet_id(p), planet_id("moon")))
        benefics, refs = a.benefic_nature()
        e.check("mercury_unaffiliated", "mercury" in benefics,
                "Mercury's conditional benefic nature modifies the fixed-trio geometry", refs, layer="qualification")
        if "mercury" not in benefics:
            e.weak.append(e.qualification[-1])
    elif f in ("lunar", "solar", "kemadruma"):
        anchor = d.parameters[0] if d.parameters else "moon"
        offsets = d.parameters[1:] if d.parameters else (2, 12)
        e.planet(anchor)
        for offset in offsets:
            occupants = [p for p in NON_LUMINARIES if a.relative_house(p, anchor) == offset]
            for p in occupants:
                e.planet(p)
            e.check(f"flank_{offset}", not occupants if f == "kemadruma" else bool(occupants),
                    f"Classical non-luminaries in relative house {offset} from {anchor} (anchor house=1): {occupants}; Sun/Moon/nodes not countable",
                    (planet_id(anchor), *(planet_id(p) for p in NON_LUMINARIES)))
        if f == "kemadruma":
            companions = [p for p in NON_LUMINARIES if a.relative_house(p, "moon") == 1]
            angular = [p for p in CLASSICAL if p != "moon" and a.planets[p]["house"] in KENDRAS]
            for p in companions + angular:
                e.planet(p)
            e.check("moon_has_non_luminary_companion", bool(companions), f"Moon companions: {companions}",
                    tuple(planet_id(p) for p in CLASSICAL), layer="cancellation")
            e.check("non_moon_classical_planet_in_lagna_kendra", bool(angular), f"Lagna kendra planets excluding Moon: {angular}",
                    ("fact.vedic.d1.lagna", *(planet_id(p) for p in CLASSICAL)), layer="cancellation")
    elif f == "parivartana":
        matches = []
        for (p, q), r in sorted(a.relations.items()):
            if not r.exchange:
                continue
            houses = (a.planets[p]["house"], a.planets[q]["house"])
            subtype = "dainya" if any(h in DUSTHANAS for h in houses) else "khala" if 3 in houses else "maha"
            if subtype != d.parameters[0]:
                continue
            pair = _Evaluation(d, a)
            pair.planet(p)
            pair.planet(q)
            pair.check("occupied_sign_exchange", True, f"{p}/{q}: actual exchanged houses={sorted(houses)}; PD class={subtype}",
                       (*a.relation_refs(p, q), *(house_id(h) for h in houses)))
            matches.append(pair.finish(p + "." + q))
        if matches:
            return matches
        e.check("matching_exchange", False, f"No direct occupied-sign exchange of class {d.parameters[0]}",
                tuple(relation_id(p, q) for p, q in a.relations))
    else:
        raise ValueError(f"Unknown Yoga family: {f}")
    if "record_inherited_dignity_and_combustion" in d.qualification_rules and _all(c.passed for c in e.formation) is True:
        e.dignity_modifiers()
    return [e.finish()]


def evaluate_yogas(chart: VedicChart):
    """Return full results AND their deterministic atom registry, including negatives."""
    try:
        atoms = YogaAtoms(chart)
    except ValueError as exc:
        profile_id = chart.calculation_config.get("calculation_profile", {}).get("profile_id")
        unknown = YogaCondition("atomic_inputs", None, str(exc), ())
        return [YogaResult(d.yoga_id, d.yoga_id, d.canonical_name, d.tradition, d.rule_version, d.source_refs,
                           "unresolved", None, None, (), (), (), (), {"passed": (), "failed": (), "unresolved": (unknown,)},
                           (), (), (), (), (), profile_id, d.relevant_domains) for d in YOGA_DEFINITIONS], {}
    results = sorted((r for d in YOGA_DEFINITIONS for r in _evaluate(d, atoms)), key=lambda r: r.instance_id)
    # The existing shared D1 Fact Layer owns this ID; add it here for a standalone closed graph too.
    atoms._fact("fact.vedic.d1.lagna", f"D1 whole-sign Lagna={atoms.lagna}", (ids.vd_lagna(),))
    for r in results:
        if set(r.evidence_fact_ids) - atoms.facts.keys():
            raise ValueError("Yoga evidence graph contains dangling fact IDs")
    return results, atoms.facts


def yoga_chart_facts(chart: VedicChart):
    """Project formed/modified/cancelled candidates through the shared Fact Layer.

    Re-evaluate cheap rules from cached atoms so pre-upgrade cached charts cannot
    smuggle legacy results. Missing old combustion data yields unresolved, not False.
    No extra reasoning/annotation/repair stage is added.
    """
    results, atoms = evaluate_yogas(chart)
    if not atoms:
        return []
    facts = [ChartFact(
        fact_id="fact.vedic.yoga.scope", system=System.VEDIC, category="foundation",
        statement=f"D1 Yoga engine={ENGINE_VERSION}; only named, versioned structural rules are evaluated. "
                  "qualified means the listed implemented checks passed, not complete classical strength. "
                  "Omitted Yoga is not proof of absence. Dhana pairs are declared structural associations; "
                  "Neecha Bhanga is separate from the specific PD VII.28 enhanced Raja branch. "
                  "Benefic-nature checks use the stated classical-seven convention, excluding nodes; "
                  "dignity and combustion inherit the existing calculation convention. "
                  "Domains are traditional topics, not guaranteed life outcomes.", highlight=(ids.vd_lagna(),))]
    used = set()
    for r in results:
        if r.formation is not True:
            continue
        details = [f"{group}/{c.condition_id}: " + c.detail + f" [passed={c.passed}]"
                   for group, cs in r.conditions.items() for c in cs]
        if r.conditions.get("alternatives_checked"):
            details.append("bhanga_clause_any uses ANY of alternatives_checked, not ALL")
        details += [c.detail + f" [passed={c.passed}]" for c in r.qualifications_checked]
        details += [c.condition_id + f" [present={c.passed}]" for c in r.cancellations_checked]
        facts.append(ChartFact(
            fact_id="fact.vedic.yoga." + r.instance_id, system=System.VEDIC, category="foundation",
            statement=f"D1 {r.canonical_name}; rule={r.yoga_id}/{r.rule_version}; tradition={r.tradition}; "
                      f"source={'; '.join(source.split(' https://', 1)[0] for source in r.source_refs)}; "
                      f"status={r.status}; geometry={r.formation}; qualified={r.qualified}; "
                      + "; ".join(details) + f"; atomic evidence={','.join(r.evidence_fact_ids)}. "
                      "Only this named structural rule/qualification was checked, not life outcomes or quantified strength.",
            highlight=tuple(ids.vd_graha(p) for p in r.participants)))
        used.update(r.evidence_fact_ids)
    # Existing D1 house/lagna facts are already supplied by build_chart_facts.
    facts.extend(atoms[ref] for ref in sorted(used) if ".atomic." in ref)
    return sorted(facts, key=lambda f: f.fact_id)
