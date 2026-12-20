"""One allocation unit is 0.0001 kg. Convert decimal input before arithmetic."""

from fractions import Fraction
from math import isfinite

SCALE = 10_000


def units(value, *, harvest=False):
    if type(value) not in (int, float) or not isfinite(value) or value < 0:
        raise ValueError("Quantity must be finite and nonnegative.")
    scaled = Fraction(str(value)) * SCALE
    if harvest and scaled.denominator != 1:
        raise ValueError("harvest_kg supports at most four decimal places.")
    return int(scaled)


def remaining_kg(limit, committed):
    remaining = Fraction(str(limit)) - Fraction(str(committed))
    return max(0, int(remaining * SCALE)) / SCALE


def fixed_targets(total, shares):
    """Largest fractional remainders first, with market ID as the stable tie-break."""
    weights = {key: Fraction(str(value)) for key, value in shares.items()}
    denominator = sum(weights.values())
    if denominator <= 0:
        raise ValueError("Sum of fixed_shares must be greater than zero.")
    exact = {key: total * weight / denominator for key, weight in weights.items()}
    targets = {key: int(value) for key, value in exact.items()}
    order = sorted(targets, key=lambda key: (targets[key] - exact[key], key))
    for key in order[:total - sum(targets.values())]:
        targets[key] += 1
    return targets
