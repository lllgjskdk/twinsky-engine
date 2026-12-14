"""Vaiseshikamsa: in how many of the Dasavarga / Shodasavarga divisions a graha is in its own
or exaltation sign, and the name JHora 8 gives that count (shown from 2 upwards)."""
from __future__ import annotations

from .common import GRAHAS, ChartInputs

DASAVARGA = ("d1", "d2", "d3", "d7", "d9", "d10", "d12", "d16", "d30", "d60")
SHODASAVARGA = ("d1", "d2", "d3", "d4", "d7", "d9", "d10", "d12", "d16", "d20", "d24", "d27", "d30", "d40",
                "d45", "d60")
# JHora's spellings. Seen in the reference exports: Dasavarga 2 to 6 and Shodasavarga 2 to 8; the
# rest are unconfirmed (JHora's transliteration is irregular: Paarijaata but Simhasana).
DASAVARGA_NAMES = {2: "Paarijaata", 3: "Uttama", 4: "Gopura", 5: "Simhasana", 6: "Paaraavata",
                   7: "Devaloka", 8: "Brahmaloka", 9: "Airaavata", 10: "Sreedhaama"}
SHODASAVARGA_NAMES = {2: "Bhedaka", 3: "Kusuma", 4: "Nagapurusha", 5: "Kanduka", 6: "Kerala",
                      7: "Kalpavriksha", 8: "ChandanaVana", 9: "Poornachandra", 10: "Uchchaisrava",
                      11: "Dhanvantari", 12: "Suryakaanta", 13: "Vidruma", 14: "Indraasana", 15: "Goloka",
                      16: "Sreevallabha"}


def vaiseshikamsa(inputs: ChartInputs) -> dict:
    result = {}
    for graha in GRAHAS:
        entry = {}
        for key, divisions, names in (("dasavarga", DASAVARGA, DASAVARGA_NAMES),
                                      ("shodasavarga", SHODASAVARGA, SHODASAVARGA_NAMES)):
            count = sum(inputs.varga_sign(inputs.longitudes[graha], d) in inputs.vaiseshikamsa_signs[graha]
                        for d in divisions)
            entry[key] = {"count": count, "name": names.get(count)}
        result[graha] = entry
    return result
