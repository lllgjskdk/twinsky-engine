"""Pure D1/D9/D10 mappings with exact part boundaries; D10 follows JHora 8's default."""

from bisect import bisect_right
import math

from .calculation_profile import VARGA_METHODS


def map_varga(natal_sign: int, exact_degree_within_sign: float,
              division: str, method_id: str) -> int:
    """Zero-based signs. Every subdivision owns [lower, upper); 30° is next sign.

    Compare directly against the represented boundary: no epsilon rounding or
    UI precision. Adjacent floating-point values remain on their correct sides.
    """
    methods = dict(VARGA_METHODS)
    if division not in {"d1", "d9", "d10"} or method_id != methods.get(division):
        raise ValueError(f"Unsupported/unresolved varga method: {division}/{method_id}")
    if isinstance(natal_sign, bool) or not isinstance(natal_sign, int) or not 0 <= natal_sign < 12:
        raise ValueError("natal_sign must be an integer in [0,12)")
    degree = exact_degree_within_sign
    if not math.isfinite(degree) or not 0 <= degree < 30:
        raise ValueError("degree within sign must be finite and in [0,30)")
    if division == "d1":
        return natal_sign
    count = int(division[1:])
    part = bisect_right(tuple(i * 30.0 / count for i in range(1, count)), degree)
    if division == "d9":
        return (natal_sign * 9 + part) % 12
    # D-10 (5-8): odd signs count forward from themselves, even signs backward from their 5th.
    return (natal_sign + part) % 12 if natal_sign % 2 == 0 else (natal_sign + 4 - part) % 12
