"""Independent, opt-in strength profile; never mutates the natal profile.

Source certification and external numerical comparison are different gates.
The registry is an acceptance manifest, not a claim that a test runner ran now.
"""
from copy import deepcopy
from dataclasses import asdict, dataclass
from hashlib import sha256
import json

from . import shadbala as sb

PROFILE_NAME = "TWINSKY_CLASSICAL_V1"
VERSION = "3.0.0"
SOURCES = {
    "RamanManual": {
        "title": "B. V. Raman, A Manual of Hindu Astrology, 1935 scan",
        "url": "https://stevehora.substack.com/api/v1/file/d4b85cda-94fe-4865-99aa-b28b68447dfb.pdf",
        "sha256": "994c3bea8ce29f030d25c61076f7dd1e5af68e074188e98eb44172a3707d5f8d",
    },
    "PVRTextbook": {
        "title": "P. V. R. Narasimha Rao, Vedic Astrology: An Integrated Approach",
        "url": "https://www.vedicastrologer.org/articles/vedic_astro_textbook.pdf",
        "sha256": "1cafa828f34764ed5e85816882df2e8f0bc014c5c57ccdb27169416e117fd4db",
    },
    "Raman1992": {
        "title": "B. V. Raman, Graha and Bhava Balas, 13th edition, 1992",
        "url": "https://astrojyotish.info/pdf/graha-bhava-balas.pdf",
        "sha256": "727c8063f64816a0c1c7f6bc577c249629854e980bf860bf4cfd8de16ec9bab2",
    },
    "BPHS_Santhanam": {
        "title": "BPHS, R. Santhanam translation; chapter-specific transcription",
        "url": "https://jyotishvidya.com/ch7.htm",
        "limitation": "Web transcription; readings and conflicting PDF readings listed in completion document.",
    },
    "JHora8Components": {
        "title": "Jagannatha Hora 8.0 output: three Shadbala component tables and 13 default-setting PDF exports for comparison",
        "url": "docs/JHORA_PARITY.md",
        "limitation": "Observed software output, not a classical text. Every listed JHora method reproduces those values "
                      "to the printed two decimals (last digit may differ by one).",
    },
    "TwinSkyV1": {
        "title": "Explicit TwinSky implementation conventions, not attributed verbatim to a classical author",
        "url": "docs/JHORA_PARITY.md",
    },
}


@dataclass(frozen=True)
class StrengthMethod:
    method_id: str
    source_id: tuple[str, ...]
    source_location: str
    formula_identity: str
    source_backed: bool = True
    implemented: bool = True
    tested: bool = True
    external_reference_status: str = "METHOD_VARIANT"
    limitations: tuple[str, ...] = ()
    method_version: str = "1.0.0"
    deterministic: bool = True
    provenance_complete: bool = True
    production_enabled: bool = False


def method_registry():
    """Return detached records so callers cannot alter process-wide certification."""
    locations = {
        "uchcha": "§20", "saptavargaja": "§§24–30; BPHS3.51–60 (D1 compound relationship convention)",
        "ojayugma": "§31", "kendra": "§§32–35; TwinSky whole-sign house ownership",
        "drekkana": "§§36–39 (15, not summary's conflicting 60)", "sthana": "§40",
        "dig": "§§41–45 (canonical ASC/MC)", "nathonnata": "§§48–51 (LAT=LMT+EOT)",
        "tribhaga": "§§56–57", "abda": "§§59–65", "masa": "§§61–66",
        "vara": "§§62–67", "hora": "§§68–70", "ayana": "§§73–75 (15-degree kranti table)",
        "kala": "§78", "naisargika": "BPHS27.14 (exact rank*60/7)",
    }
    formulas = {
        "uchcha": "shortest(debilitation,longitude)/3",
        "saptavargaja": "sum seven dignity weights; D1-only moolatrikona; compound friendship from D1",
        "ojayugma": "15 per preferred parity in D1 and D9",
        "kendra": "whole-sign angular/succedent/cadent=60/30/15",
        "drekkana": "15 for sex-matched ten-degree third, else 0",
        "sthana": "sum Uchcha,Saptavargaja,OjaYugma,Kendra,Drekkana",
        "dig": "shortest(longitude,weak ASC/MC angle)/3",
        "nathonnata": "day=5*min(LAT_hour,24-LAT_hour); day group/day; night group/60-day; Mercury/60",
        "tribhaga": "60 to sunrise/sunset interval third lord; Jupiter always 60",
        "abda": "15 to Wednesday+3*floor(Ahargana/360) modulo seven",
        "masa": "30 to Wednesday+2*floor(Ahargana/30) modulo seven",
        "vara": "45 to weekday lord of previous sunrise local-mean date",
        "hora": "60 to fixed 60-minute hour lord counted from previous sunrise",
        "ayana": "60/48*(24+polarity*tabular_kranti); Mercury abs(kranti); Sun doubled",
        "kala": "sum nine time components including signed Yuddha",
        "naisargika": "rank in Saturn,Mars,Mercury,Jupiter,Venus,Moon,Sun times 60/7",
    }
    registry = {
        name: StrengthMethod(sb.COMPONENT_METHOD_IDS[name],
            ("BPHS_Santhanam",) if name == "naisargika" else ("Raman1992", "TwinSkyV1"),
            locations[name], formulas[name]) for name in locations
    }
    jhora = dict(external_reference_status="EXACT_MATCH")
    registry.update({
        "saptavargaja": StrengthMethod("jhora8_saptavargaja_v2", ("JHora8Components", "Raman1992"),
            "JHora 8 component tables and PDF totals; Raman §§24–30 weights",
            "Raman seven-varga dignity weights with D1 compound friendship, over the configured vargas "
            "(JHora 8 defaults: the displayed D2/D3/D7/D9/D12/D30)", **jhora),
        "drekkana": StrengthMethod("jhora8_drekkana_d3_trine_v1", ("JHora8Components", "Raman1992"),
            "JHora 8 PDF totals; Raman §§36–39 sexes",
            "15 when the D-3 sign is 1st/5th/9th from the D-1 sign and that third matches the planet's sex "
            "(male 1st, neuter 2nd, female 3rd); otherwise 0", **jhora),
        "paksha": StrengthMethod("jhora8_paksha_v1", ("JHora8Components", "Raman1992"),
            "JHora 8 component tables, Case A and PDF totals; Raman §55 Moon doubling",
            "b=shortest(Sun,Moon)/3; benefic b, malefic 60-b, Moon doubled; Moon benefic when >=90 degrees from the Sun; "
            "Mercury benefic only while the Moon is and its nearest graha is benefic", **jhora,
            limitations=("Mercury rule fits 17 observations; 'no malefic within 5.5-16.7 degrees' fits them equally.",)),
        "ayana": StrengthMethod("jhora8_ayana_fixed23_v1", ("JHora8Components", "Raman1992"),
            "JHora 8 component tables; Raman §§73–75 kranti table",
            "60/48*(24+polarity*kranti(sidereal+23 degrees)); Mercury abs(kranti); Sun doubled", **jhora),
        "naisargika": StrengthMethod("jhora8_naisargika_table_v1", ("JHora8Components", "BPHS_Santhanam"),
            "JHora 8 component tables; BPHS27.14", "printed table 60, 51.43, 42.85, 34.28, 25.70, 17.14, 8.57", **jhora),
        "dig": StrengthMethod("jhora8_dig_equal_house_v1", ("JHora8Components", "Raman1992"),
            "JHora 8 component tables; Raman §§41–45",
            "shortest(longitude, weak point)/3 with ASC and the equal-house 10th cusp ASC+270 in place of the true MC",
            external_reference_status="EXACT_MATCH"),
        "nathonnata": StrengthMethod("jhora8_nathonnata_equal_house_v1", ("JHora8Components", "Raman1992"),
            "JHora 8 component tables; Raman §§48–51 day/night groups",
            "day=shortest(Sun, ASC+90)/3; Sun,Jupiter,Venus=day; Moon,Mars,Saturn=60-day; Mercury=60",
            external_reference_status="EXACT_MATCH"),
        "yuddha": StrengthMethod("jhora8_yuddha_zero_v1", ("JHora8Components",),
            "JHora 8 component tables and Case B", "0 for every planet, as JHora 8 prints it", **jhora,
            limitations=("Only Jupiter-Saturn wars inside 1 degree were observed (three charts); the classical pairs stay as detail.",)),
        "cheshta": StrengthMethod("jhora8_cheshta_v1", ("JHora8Components", "Raman1992"),
            "JHora 8 component tables and PDF Ishta/Kashta; Raman Tables IV–IX pp112–117",
            "Raman table means at the clock time read as LMT; Venus seeghra correction 0.001/yr; "
            "kendra = shortest(seeghrochcha, (sidereal true + mean)/2)/3 without wrap", **jhora,
            limitations=("Mercury/Venus seeghra offsets -0.0314/-0.0258 degrees are fitted on 16 JHora charts.",
                         "Sun/Moon values are display-only: Sun = shortest(Sun, 247)/3, Moon = Paksha arc/3.",
                         "Supported interval 1600..2400.")),
        "drik": StrengthMethod("jhora8_drik_v1", ("JHora8Components", "BPHS_Santhanam"),
            "JHora 8 component tables and PDF totals; BPHS26.6–12",
            "sum BPHS special-aspect virupas (Jupiter 5th/9th falling linearly to the ordinary value) * nature / 4; "
            "natures as jhora8_paksha_v1; nodes do not cast aspects", **jhora),
        "total": StrengthMethod("raman_total_no_duplicate_luminaries_v1", ("Raman1992",),
            "§§121–122, pp89–90; requirement table p109",
            "sum six raw components; Sun/Moon extra Cheshta=0; required rupa=5,6,5,7,6.5,5.5,5"),
        "phala": StrengthMethod("raman_ishta_kashta_v1", ("Raman1992", "JHora8Components"), "§§136–139",
            "I=sqrt(U*C); K=sqrt((60-U)*(60-C)); C = the JHora Cheshta, including the display-only Sun/Moon values",
            external_reference_status="EXACT_MATCH"),
        "rashmi": StrengthMethod("parasara_rashmi_v1", ("BPHS_Santhanam",), "BPHS28.2–6",
            "U_r=1+U_arc/30; C_r=1+C_arc/30; Subha=(U_r+C_r)/2; Asubha=8-Subha; I=5*(U_r+C_r-2); K=60-I"),
        "bhava": StrengthMethod("jhora8_bhava_v1", ("JHora8Components", "Raman1992"),
            "JHora 8 PDF Bhava Bala tables; Raman §§124–133",
            "lord Shadbala + house-type Dig at the midpoint + jhora8 aspects to the midpoint "
            "(Mercury and Jupiter in full, others quarter; Mercury benefic)", **jhora),
        "bhava_geometry": StrengthMethod("jhora8_equal_house_from_lagna_v1", ("JHora8Components",),
            "JHora 8 PDF Bhava Bala tables", "house h midpoint = ASC + 30*(h-1)", **jhora),
        "vimsopaka": StrengthMethod("jhora8_vimsopaka_v1", ("JHora8Components", "BPHS_Santhanam"),
            "JHora 8 PDF Vimsopaka tables; BPHS7.17–27",
            "sum(weight*points/20); own=20, else compound relationship inside that varga 18/15/10/7/5; "
            "Saptavarga weights D1 5, D2 2, D3 3, D7 1, D9 2.5, D12 4.5, D30 2; nodes befriend Venus/Saturn, "
            "oppose Sun/Moon/Mars, never own", **jhora),
        "input": StrengthMethod("canonical_strength_inputs_v1", ("TwinSkyV1",),
            "canonical AstronomyContext and frozen natal CalculationProfile", "identity-preserving input projection"),
    })
    return {name: {**asdict(record), "method_certified": record.source_backed and record.implemented}
            for name, record in registry.items()}


def calculation_profile(natal_profile):
    if not natal_profile.get("profile_id") or not natal_profile.get("fingerprint"):
        raise ValueError("canonical natal profile identity required")
    methods = method_registry()
    mapping = {"sthana": "sthana", "dig": "dig", "natonnata": "nathonnata", "paksha": "paksha",
               "tribhaga": "tribhaga", "abda": "abda", "maasa": "masa", "vaara": "vara",
               "hora": "hora", "ayana": "ayana", "yuddha": "yuddha", "cheshta": "cheshta",
               "drig": "drik", "naisargika": "naisargika"}
    settings = {name + "_method": methods[key]["method_id"] for name, key in mapping.items()}
    settings["total_policy"] = methods["total"]["method_id"]
    settings["cheshta_variant"] = "jhora8_v1"
    settings["bhava_geometry_method"] = methods["bhava_geometry"]["method_id"]
    settings["node_vimsopaka_supported"] = True
    settings.update(phala_method=methods["phala"]["method_id"], rashmi_method=methods["rashmi"]["method_id"],
                    bhava_method=methods["bhava"]["method_id"], vimsopaka_method=methods["vimsopaka"]["method_id"])
    identity = {"name": PROFILE_NAME, "version": VERSION, "settings": settings,
                "natal_profile_id": natal_profile["profile_id"], "natal_fingerprint": natal_profile["fingerprint"],
                "methods": {k: (v["method_id"], v["method_version"], v["formula_identity"]) for k, v in methods.items()}}
    fingerprint = sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return {**identity, "profile_id": PROFILE_NAME + "-" + fingerprint[:16], "fingerprint": fingerprint,
            "production_enabled": False}


def capability_report():
    registry = method_registry()
    active = {k: registry[k] for k in (*sb.STHANA, *sb.KALA, *sb.SIX, "total",
                                     "phala", "rashmi", "bhava", "bhava_geometry", "vimsopaka")}
    blocked = {k: v["limitations"] for k, v in active.items()
               if not all(v[field] for field in ("source_backed", "implemented", "tested", "deterministic", "provenance_complete"))}
    return {"profile_name": PROFILE_NAME, "method_matrix": deepcopy(registry),
            "calculation_ready": not blocked, "phase4_complete": not blocked,
            "completion_status": "BLOCKED_COMPONENTS" if blocked else "TWINSKY_CLASSICAL_V1_COMPLETE",
            "blocked_components": blocked, "production_enabled": False,
            "rollout_stage": "calculation_only", "external_match_is_completion_gate": False}
