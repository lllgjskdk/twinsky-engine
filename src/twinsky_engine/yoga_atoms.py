"""Read-only D1 atoms for Yoga: no ephemeris, chart casting or varga imports.

Relations are computed once from already calculated placements/aspect targets.
Fact IDs are chart-local, just like the existing D1 facts; chat supplies owner scope.
"""
from dataclasses import dataclass
from itertools import combinations
from math import isfinite

from . import ids
from .precision import allows_fact, birth_precision
from .schema import ChartFact, System, VedicChart

CLASSICAL = tuple(sorted(("sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn")))
NON_LUMINARIES = tuple(p for p in CLASSICAL if p not in ("sun", "moon"))
KENDRAS = (1, 4, 7, 10)
DUSTHANAS = (6, 8, 12)


def planet_id(planet):
    return f"fact.vedic.d1.atomic.planet.{planet}"


def house_id(house):
    return f"fact.vedic.d1.house.{house}"


def relation_id(a, b):
    return "fact.vedic.d1.atomic.relation." + ".".join(sorted((a, b)))


@dataclass(frozen=True)
class Relation:
    conjunction: bool
    exchange: bool
    a_aspects_b: bool
    b_aspects_a: bool

    @property
    def connected(self):
        return self.conjunction or self.exchange or (self.a_aspects_b and self.b_aspects_a)


class YogaAtoms:
    """Detached projection; missing/inconsistent input is not silently defaulted."""

    def __init__(self, chart: VedicChart):
        if not allows_fact(birth_precision(chart.birth), "house"):
            raise ValueError("birth precision does not permit D1 house-based Yoga")
        if chart.division != "d1" or chart.house_system != "whole_sign" or chart.lagna_rasi not in ids.RASIS:
            raise ValueError("Yoga requires a whole-sign D1 chart")
        self.profile_id = chart.calculation_config.get("calculation_profile", {}).get("profile_id")
        if not self.profile_id:
            raise ValueError("missing calculation_profile_id")
        self.lagna = chart.lagna_rasi
        self.planets = {}
        self.houses = {}
        self.facts = {}
        for h in range(1, 13):
            data = chart.houses.get(h)
            if not data or data.get("rasi") != ids.RASIS[(ids.RASIS.index(self.lagna) + h - 1) % 12]:
                raise ValueError(f"missing/inconsistent house {h}")
            if data.get("lord") not in CLASSICAL:
                raise ValueError(f"missing classical lord for house {h}")
            self.houses[h] = {"rasi": data["rasi"], "lord": data["lord"]}
            self._fact(house_id(h), f"D1 house {h}: sign={data['rasi']}; lord={data['lord']}.",
                       (ids.vd_house(h), ids.vd_graha(data["lord"])))
        self.sign_lords = {v["rasi"]: v["lord"] for v in self.houses.values()}
        from twinsky_engine._vendor.dashaflow.constants import SIGN_LORDS
        if self.sign_lords != {s.lower(): p.lower() for s, p in SIGN_LORDS.items()}:
            raise ValueError("house lord atoms disagree with classical sign ownership")
        for p in CLASSICAL:
            d = chart.grahas.get(p, {})
            sign, house = d.get("rasi"), d.get("house")
            if sign not in ids.RASIS or house not in self.houses or self.houses[house]["rasi"] != sign:
                raise ValueError(f"missing/inconsistent placement: {p}")
            degree = d.get("degree")
            if not isinstance(degree, (float, int)) or not isfinite(degree) or not 0 <= degree < 30:
                raise ValueError(f"missing/invalid degree: {p}")
            aspects = d.get("aspects")
            if not isinstance(aspects, (list, tuple)) or any(s not in ids.RASIS for s in aspects):
                raise ValueError(f"missing/invalid aspect targets: {p}")
            if d.get("dignity") not in {None, "exalted", "own_sign", "mooltrikona", "great_friend", "friend",
                                       "neutral", "enemy", "great_enemy", "debilitated"}:
                raise ValueError(f"invalid dignity: {p}")
            self.planets[p] = {"rasi": sign, "house": house, "degree": degree,
                               "dignity": d.get("dignity"), "combust": d.get("combust"),
                               "retrograde": d.get("retrograde"), "aspects": tuple(sorted(aspects))}
            self._fact(planet_id(p),
                       f"D1 {p}: sign={sign}; house={house}; degree={degree}; "
                       f"dignity={d.get('dignity', 'unknown')}; combustion={d.get('combust', 'unknown')}; "
                       f"retrograde={d.get('retrograde', 'unknown')}; "
                       f"graha_drishti_targets={','.join(sorted(aspects))}. "
                       "Dignity/combustion conventions are inherited from the calculation profile, not a strength score.",
                       (ids.vd_graha(p), ids.vd_house(house), ids.vd_rasi(sign)))
        self.relations = {}
        for a, b in combinations(CLASSICAL, 2):
            ad, bd = self.planets[a], self.planets[b]
            r = Relation(ad["rasi"] == bd["rasi"],
                         self.sign_lords[ad["rasi"]] == b and self.sign_lords[bd["rasi"]] == a,
                         bd["rasi"] in ad["aspects"], ad["rasi"] in bd["aspects"])
            self.relations[a, b] = r
            self._fact(relation_id(a, b),
                       f"D1 {a}/{b}: same-sign conjunction={r.conjunction}; "
                       f"direct occupied-sign exchange={r.exchange}; "
                       f"{a} graha-aspects {b}={r.a_aspects_b}; {b} graha-aspects {a}={r.b_aspects_a}. "
                       "Includes precomputed special Mars/Jupiter/Saturn aspects; one-way aspect is not mutual sambandha.",
                       (ids.vd_graha(a), ids.vd_graha(b)))

    def _fact(self, fact_id, statement, highlight):
        self.facts[fact_id] = ChartFact(fact_id=fact_id, system=System.VEDIC,
                                     category="foundation", statement=statement,
                                     highlight=tuple(sorted(set(highlight))))

    def relative_house(self, planet, reference):
        return (ids.RASIS.index(self.planets[planet]["rasi"]) -
                ids.RASIS.index(self.planets[reference]["rasi"])) % 12 + 1

    def relation(self, a, b):
        # A planet never forms a relation with itself, even when it owns two houses.
        if a == b:
            return Relation(False, False, False, False)
        r = self.relations[tuple(sorted((a, b)))]
        return r if a < b else Relation(r.conjunction, r.exchange, r.b_aspects_a, r.a_aspects_b)

    def relation_refs(self, a, b):
        return (planet_id(a),) if a == b else (planet_id(a), planet_id(b), relation_id(a, b))

    def benefic_nature(self):
        """Explicit classical-seven convention. No self-aspect/self-conjunction.

        Moon waxing = elongation strictly between 0 and 180 degrees. Mercury
        counts when not conjoined with Sun/Mars/Saturn/waning Moon. Nodes are
        excluded from this named convention. Only existing D1 degrees are used.
        """
        def longitude(p):
            return ids.RASIS.index(self.planets[p]["rasi"]) * 30 + self.planets[p]["degree"]
        waxing = 0 < (longitude("moon") - longitude("sun")) % 360 < 180
        malefics = ("sun", "mars", "saturn") + (() if waxing else ("moon",))
        mercury_benefic = not any(self.relation("mercury", p).conjunction for p in malefics)
        benefics = ("jupiter", "venus") + (("moon",) if waxing else ()) + (("mercury",) if mercury_benefic else ())
        ref = "fact.vedic.d1.atomic.benefic_nature"
        self._fact(ref, f"D1 classical-seven convention: Moon waxing={waxing}; "
                   f"Mercury unaffiliated with natural malefics={mercury_benefic}; "
                   "0<lunar elongation<180; Mercury excludes conjunction with Sun/Mars/Saturn/waning Moon; nodes excluded.",
                   tuple(ids.vd_graha(p) for p in CLASSICAL))
        return benefics, (ref, *(planet_id(p) for p in CLASSICAL))

    def benefic_support(self, target):
        benefics, nature_refs = self.benefic_nature()
        supporters = tuple(sorted(p for p in benefics if p != target and
                                 (self.relation(p, target).conjunction or self.relation(p, target).a_aspects_b)))
        ref = f"fact.vedic.d1.atomic.benefic_support.{target}"
        self._fact(ref, f"D1 classical-seven benefic support of {target}: {list(supporters)}; "
                   "another benefic conjoins or directs a graha aspect at target; self-support excluded.",
                   tuple(ids.vd_graha(p) for p in CLASSICAL))
        return supporters, (ref, *nature_refs)
