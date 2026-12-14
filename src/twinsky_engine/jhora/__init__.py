"""JHora 8 systems beyond the natal chart: birth panchanga, arudhas, pindas,
vaiseshikamsa and the other dashas, computed as JHora 8 prints them at its defaults.

Each rule was decoded from the reference JHora exports and is checked against them in
local regression tests; docs/JHORA_PARITY.md lists the rules in words.

``jhora_systems(chart)`` computes them once per chart (about 0.3 s) and keeps the result on the
chart object outside its dataclass fields, so ``to_dict()`` and the consistency snapshot do not
change, while a pickled chart carries it. Two threads that ask for
the same fresh chart at once may both compute it; the results are identical.
"""
from __future__ import annotations

import logging

from .. import ephemeris
from .._vendor.dashaflow.swiss_state import SWISS_LOCK

from .arudha import arudhas
from .common import ChartInputs
from .dashas import ashtottari, kalachakra, kalachakra_start, tribhagi, yogini
from .panchanga import birth_panchanga
from .pinda import bhinnashtakavargas, pindas
from .rasi_dashas import (drig, lagna_kendradi, moola, narayana, niryana_shoola, shoola, sree_lagna,
                          sudasa)
from .vaiseshikamsa import vaiseshikamsa

logger = logging.getLogger(__name__)
FORMULA_VERSION = "jhora8-systems-1.0.0"
REQUIRED_SCOPE = frozenset({"lagna", "houses", "dasha", "vargas"})
# The dashas in the order JHora 8 lists them, with whether each runs through grahas or signs.
DASHA_SYSTEMS = (
    ("ashtottari", ashtottari, "graha"),
    ("tribhagi", tribhagi, "graha"),
    ("yogini", yogini, "graha"),
    ("kalachakra", kalachakra, "sign"),
    ("narayana", narayana, "sign"),
    ("lagna_kendradi", lagna_kendradi, "sign"),
    ("shoola", shoola, "sign"),
    ("niryana_shoola", niryana_shoola, "sign"),
    ("drig", drig, "sign"),
    ("sudasa", sudasa, "sign"),
    ("moola", moola, "graha"),
)
DASHA_KIND = {name: kind for name, _, kind in DASHA_SYSTEMS}
_ATTRIBUTE = "_jhora_systems"


def _attempt(label, function, *args):
    try:
        return function(*args)
    except Exception:  # a system that cannot be cast (no sunrise at a polar latitude, say) leaves the others
        logger.warning("JHora system %s not computed", label, exc_info=True)
        return None


def compute(inputs: ChartInputs) -> dict:
    lagna_av = _attempt("lagna_ashtakavarga", bhinnashtakavargas, inputs)
    start = _attempt("kalachakra_start", kalachakra_start, inputs)
    return {
        "formula_version": FORMULA_VERSION,
        "panchanga": _attempt("panchanga", birth_panchanga, inputs),
        "arudhas": _attempt("arudhas", arudhas, inputs),
        "pindas": _attempt("pindas", pindas, inputs),
        "lagna_ashtakavarga": lagna_av["lagna"] if lagna_av else None,
        "vaiseshikamsa": _attempt("vaiseshikamsa", vaiseshikamsa, inputs),
        "sree_lagna": _attempt("sree_lagna", sree_lagna, inputs),
        "kalachakra": None if start is None else {
            "pada": start["pada"], "savya": start["savya"], "paramayush": start["paramayush"],
            "deha": start["deha"], "jiva": start["jiva"]},
        "dashas": {name: _attempt(name, system, inputs) for name, system, _ in DASHA_SYSTEMS},
    }


def available(chart) -> bool:
    return (REQUIRED_SCOPE <= set(getattr(chart, "available_scope", None) or ())
            and "astronomy_context" in (getattr(chart, "calculation_config", None) or {}))


def jhora_systems(chart) -> dict:
    """The JHora systems of a Vedic chart, or {} when its birth time does not allow them."""
    cached = chart.__dict__.get(_ATTRIBUTE)
    if cached is not None:
        return cached
    if not available(chart):
        return {}
    with SWISS_LOCK:
        ephemeris.set_ephe_path(chart.calculation_config["ephe_path"])
        cached = compute(ChartInputs.from_chart(chart))
    chart.__dict__[_ATTRIBUTE] = cached
    return cached
