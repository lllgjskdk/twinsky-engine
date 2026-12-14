"""Version the implemented calculation conventions.

The varga methods, Vimshottari year, angles and karaka scheme follow JHora 8's
defaults, verified item by item against 13 JHora PDF exports
(local reference set). This manifest describes the current engine,
including known approximations; birth-specific inputs stay outside its identity.
"""

from dataclasses import dataclass
from hashlib import sha256
import json
from .swiss_state import swiss_locked


VARGA_PROFILE = "jhora8_default_v1"
# JHora with its "Trd" (Parasara) variants for D-3, D-7, D-10, D-16, D-24 and D-60, as the reference
# second JHora install prints them (three exports of 2026-11-27).
TRADITIONAL_VARGA_PROFILE = "jhora8_traditional_v1"
VARGA_PROFILES = frozenset({VARGA_PROFILE, TRADITIONAL_VARGA_PROFILE})
# Saved profiles name the pre-JHora-default formulas; they are cast with the current ones.
LEGACY_VARGA_PROFILES = frozenset({"jhora_pvr_traditional_v1"})
VIMSHOTTARI_YEAR_DEFINITION = "sun_true_sidereal_transit_360"
VARGA_METHODS = (
    ("d1", "sidereal_rasi"),
    ("d2", "uma_shambhu_parivritti_even_reversed"),
    ("d3", "parivritti_even_reversed"),
    ("d4", "own_kendra_quarters"),
    ("d5", "odd_aries_aquarius_sagittarius_gemini_libra_even_taurus_virgo_pisces_capricorn_scorpio"),
    ("d6", "odd_aries_even_libra"),
    ("d7", "odd_own_even_seventh_reversed"),
    ("d8", "modality_aries_sagittarius_leo"),
    ("d9", "harmonic_nine"),
    ("d10", "odd_own_even_fifth_reversed"),
    ("d11", "anti_zodiacal_seed_forward_parts"),
    ("d12", "own_sign_forward_parts"),
    ("d16", "parivritti_even_reversed"),
    ("d20", "modality_aries_sagittarius_leo"),
    ("d24", "odd_leo_forward_even_cancer_reversed"),
    ("d27", "element_aries_cancer_libra_capricorn"),
    ("d30", "unequal_parasari_segments_current"),
    ("d40", "odd_aries_even_libra"),
    ("d45", "modality_aries_leo_sagittarius"),
    ("d60", "odd_aries_forward_even_pisces_reversed"),
)
TRADITIONAL_VARGA_METHODS = tuple((division, {
    "d3": "parasara_first_fifth_ninth", "d7": "odd_own_even_seventh_forward",
    "d10": "odd_own_even_ninth_forward", "d16": "modality_aries_leo_sagittarius",
    "d24": "odd_leo_even_cancer_forward", "d60": "own_sign_forward_parts",
}.get(division, method)) for division, method in VARGA_METHODS)


def varga_methods(profile=VARGA_PROFILE):
    return TRADITIONAL_VARGA_METHODS if profile == TRADITIONAL_VARGA_PROFILE else VARGA_METHODS


@dataclass(frozen=True)
class CalculationProfile:
    """Only supported options are constructible; no silent profile fallback."""

    node_mode: str = "true_node"
    karaka_scheme: str = "eight"
    varga_profile: str = VARGA_PROFILE
    ayanamsa: str = "true_citra"

    def __post_init__(self):
        if self.node_mode not in {"true_node", "mean_node"}:
            raise ValueError(f"Unsupported node mode: {self.node_mode!r}")
        if self.karaka_scheme not in {"seven", "eight"}:
            raise ValueError(f"Unsupported karaka scheme: {self.karaka_scheme!r}")
        if self.varga_profile in LEGACY_VARGA_PROFILES:
            object.__setattr__(self, "varga_profile", VARGA_PROFILE)
        if self.varga_profile not in VARGA_PROFILES:
            raise ValueError(f"Unsupported varga profile: {self.varga_profile!r}")
        if self.ayanamsa not in {"true_citra", "lahiri"}:
            raise ValueError(f"Unsupported ayanamsa: {self.ayanamsa!r}")

    @staticmethod
    def planetary_flags(swe):
        return swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_TRUEPOS | swe.FLG_SPEED

    @swiss_locked
    def configure(self, swe, ephe_path):
        swe.set_ephe_path(ephe_path)
        swe.set_sid_mode(swe.SIDM_TRUE_CITRA if self.ayanamsa == "true_citra" else swe.SIDM_LAHIRI)

    @property
    def house_code(self):
        return b"W"

    def to_dict(self):
        import pytz
        from twinsky_engine import ephemeris as swe

        settings = {
            "profile_version": "4.0.0",
            "zodiac": "sidereal",
            "ayanamsa": self.ayanamsa,
            "ayanamsa_parameters": {"sidereal_mode": int(swe.SIDM_TRUE_CITRA if self.ayanamsa == "true_citra" else swe.SIDM_LAHIRI), "custom": None},
            "node_mode": self.node_mode,
            "node_retrograde_convention": "legacy_nodes_always_retrograde",
            "canonical_node_motion": "actual_speed_sign_ketu_same_speed_as_rahu",
            "karaka_scheme": self.karaka_scheme,
            "ephemeris_engine": swe.engine_description()["engine"],
            "ephemeris_version": str(swe.version),
            "binding_build": str(swe.__version__),
            "position_mode": "geocentric_true_ecliptic_of_date",
            "planetary_flags": int(self.planetary_flags(swe)),
            "house_method": "whole_sign",
            "calendar": "proleptic_gregorian",
            "time_basis": "local_civil_to_utc_to_julian_day_ut_delta_t_table",
            "input_precision": "DATE_TIME_RANGE_MINUTE_SECOND",
            "timezone_engine": "pytz",
            "timezone_engine_version": str(pytz.__version__),
            "timezone_data_version": str(pytz.OLSON_VERSION),
            "sunrise_definition": {
                "status": "mixed_legacy_unresolved",
                "avastha": "solar_center_no_refraction_apparent_topocentric_previous_rise",
                "panchang": "legacy_swe_defaults_ut_civil_day_exception_fallback",
                "simplified_shadbala_day_night": "ascendant_sun_longitude_half_circle",
                "formal_shadbala": "solar-centre-no-refraction-apparent-time-v1",
                "observer_altitude_metres": 0.0,
            },
            "varga_methods": {
                division: {"method_id": method, "formula_version": "1.0.0"}
                for division, method in varga_methods(self.varga_profile)
            },
            "vimshottari": {
                "year_definition": VIMSHOTTARI_YEAR_DEFINITION,
                "start_reference": "birth_moon_nakshatra_elapsed_fraction",
                "antardasha_method": "parent_lord_first_proportional_120_year_cycle",
                "precision": "unrounded_moon_to_exact_year_fractions_to_sun_transit_utc_microseconds",
                "interval": "[start,end)",
                "formula_version": "vimshottari-solar-transit-3.0.0",
            },
            "formula_versions": {
                "astrometry": "jpl-de440-ascendant-plus-nutation-4.0.0",
                "houses": "whole-sign-1.0.0",
                "dignity_d1": "dashaflow-compound-legacy-1.0.0",
                "dignity_varga": "sign-natural-relationship-1.0.0",
                "aspects": "sign-target-graha-drishti-1.0.0",
                "yoga": "dashaflow-unverified-legacy-1.0.0",
                "formal_yoga": "classical-yoga-1.0.0",
                "yoga_atoms": "d1-existing-placements-relations-1.0.0",
                "shadbala": "dashaflow-simplified-quarantined-1.0.0",
                "formal_shadbala": "classical-sixfold-1.0.0-development-only",
            },
        }
        canonical = json.dumps(settings, sort_keys=True, separators=(",", ":"), allow_nan=False)
        fingerprint = sha256(canonical.encode("utf-8")).hexdigest()
        return {
            "profile_id": f"twinsky-natal-v1-{fingerprint[:16]}",
            "fingerprint": fingerprint,
            **settings,
            "validation": {
                "jhora_compatible": False,
                "status": "partially_verified",
                "jhora_verified": {
                    "reference": "JHora 8.0 default settings, 13 PDF exports (tests/fixtures/jhora_exports)",
                    "items": ["lagna_and_graha_longitudes", "twenty_varga_placements", "eight_chara_karakas",
                              "vimshottari_md_ad_dates", "bhinnashtakavarga_and_sav", "avasthas_nine_grahas",
                              "panchanga_names"],
                },
                "unresolved": [
                    "uniform_sunrise_definition",
                    "complete_strength_formulas_and_component_references",
                ],
            },
        }
