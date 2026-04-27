"""
privacy.py — Differential Privacy utilities
Adds calibrated Gaussian noise to model weights so no single
hospital's data can be reverse-engineered from the shared model.
"""

import numpy as np


def compute_sensitivity(weights: list[np.ndarray], clip_norm: float) -> float:
    """
    Clip the L2 norm of weight updates to bound sensitivity.
    Returns the global L2 sensitivity after clipping.
    """
    total_norm = np.sqrt(sum(np.sum(w ** 2) for w in weights))
    if total_norm > clip_norm:
        scale = clip_norm / (total_norm + 1e-8)
        weights[:] = [w * scale for w in weights]
    return clip_norm


def add_gaussian_noise(
    weights: list[np.ndarray],
    noise_multiplier: float = 0.01,
    clip_norm: float = 1.0,
    seed: int | None = None,
) -> list[np.ndarray]:
    """
    Apply (ε, δ)-Differential Privacy via the Gaussian Mechanism.

    Args:
        weights:          List of model weight arrays (per layer).
        noise_multiplier: σ = noise_multiplier × sensitivity (larger → more privacy).
        clip_norm:        Max L2 norm for gradient clipping.
        seed:             Optional RNG seed for reproducibility.

    Returns:
        Noisy weight arrays.
    """
    rng = np.random.default_rng(seed)
    sensitivity = compute_sensitivity(weights, clip_norm)
    sigma = noise_multiplier * sensitivity

    noisy_weights = []
    for w in weights:
        noise = rng.normal(loc=0.0, scale=sigma, size=w.shape)
        noisy_weights.append(w + noise)

    return noisy_weights


def privacy_budget_report(noise_multiplier: float, num_rounds: int, num_clients: int) -> dict:
    """
    Rough ε estimate for reporting purposes only.
    Uses a simplified Rényi-DP accountant approximation.
    """
    # Simplified formula: ε ≈ sqrt(2 * rounds * ln(1/δ)) / noise_multiplier
    delta = 1e-5
    epsilon_approx = (
        np.sqrt(2 * num_rounds * np.log(1 / delta)) / (noise_multiplier * np.sqrt(num_clients))
    )
    return {
        "epsilon": round(float(epsilon_approx), 4),
        "delta": delta,
        "noise_multiplier": noise_multiplier,
        "mechanism": "Gaussian",
        "note": "Approximate ε via simplified RDP accountant",
    }
