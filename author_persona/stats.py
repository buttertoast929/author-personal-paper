"""Small, dependency-free statistical helpers used by the analysis."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from statistics import NormalDist, fmean, pstdev
from typing import Sequence


def safe_mean(values: Sequence[float]) -> float:
    return float(fmean(values)) if values else 0.0


def safe_pstdev(values: Sequence[float]) -> float:
    return float(pstdev(values)) if len(values) > 1 else 0.0


def zscore(value: float, mean: float, sd: float) -> float:
    if sd <= 1e-12:
        return 0.0
    return (value - mean) / sd


def quantile(values: Sequence[float], q: float) -> float:
    """Linear-interpolated (type 7) quantile of a sequence."""

    if not values:
        raise ValueError("quantile requires at least one value")
    if not 0.0 <= q <= 1.0:
        raise ValueError("q must be between 0 and 1")
    data = sorted(values)
    if len(data) == 1:
        return float(data[0])
    position = (len(data) - 1) * q
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return float(data[lower])
    weight = position - lower
    return float(data[lower] * (1.0 - weight) + data[upper] * weight)


def normal_index(z: float) -> float:
    """Map a z-score to a 0-100 within-corpus relative index via Φ(z)."""

    return 100.0 * NormalDist().cdf(z)


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b):
        raise ValueError("vectors must have the same length")
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a <= 1e-15 or norm_b <= 1e-15:
        return 0.0
    return dot / (norm_a * norm_b)


@dataclass(frozen=True)
class PermanovaResult:
    """Result of a one-way permutation MANOVA on Euclidean distances."""

    n_segments: int
    n_groups: int
    n_permutations: int
    pseudo_f: float | None
    r2: float
    p_value: float
    feature_keys: tuple[str, ...]


def _group_centroids(
    vectors: Sequence[Sequence[float]], labels: Sequence[str]
) -> tuple[dict[str, list[float]], dict[str, int]]:
    sums: dict[str, list[float]] = {}
    counts: dict[str, int] = {}
    d = len(vectors[0]) if vectors else 0
    for vector, label in zip(vectors, labels):
        if label not in sums:
            sums[label] = [0.0] * d
            counts[label] = 0
        target = sums[label]
        for j, value in enumerate(vector):
            target[j] += value
        counts[label] += 1
    centroids = {
        label: [value / counts[label] for value in values]
        for label, values in sums.items()
    }
    return centroids, counts


def _within_ss(
    vectors: Sequence[Sequence[float]], labels: Sequence[str]
) -> float:
    centroids, _ = _group_centroids(vectors, labels)
    total = 0.0
    for vector, label in zip(vectors, labels):
        centroid = centroids[label]
        total += sum((value - c) ** 2 for value, c in zip(vector, centroid))
    return total


def _between_ss(
    vectors: Sequence[Sequence[float]], labels: Sequence[str]
) -> float:
    n = len(vectors)
    d = len(vectors[0]) if vectors else 0
    global_mean = [
        sum(vector[j] for vector in vectors) / n for j in range(d)
    ]
    total = 0.0
    centroids, counts = _group_centroids(vectors, labels)
    for label, count in counts.items():
        centroid = centroids[label]
        total += count * sum((c - g) ** 2 for c, g in zip(centroid, global_mean))
    return total


def permanova(
    rows: Sequence[dict[str, float]],
    labels: Sequence[str],
    feature_keys: Sequence[str],
    seed: int = 42,
    permutations: int = 999,
) -> PermanovaResult:
    """One-way permutation test based on Euclidean distances.

    Features are standardised across segments before distances are computed.
    The pseudo-F statistic compares between-author and within-author variation.
    Permuting segment labels gives an approximate p-value.  This treats
    segments as exchangeable and therefore ignores clustering of segments
    within works; interpret it as an exploratory measure of stylistic
    separability.
    """

    n = len(rows)
    if n != len(labels):
        raise ValueError("rows and labels must have the same length")
    if n == 0:
        raise ValueError("permanova requires at least one row")
    if permutations < 1:
        raise ValueError("permutations must be at least 1")
    keys = tuple(feature_keys)
    groups = sorted(set(labels))
    k = len(groups)
    if k < 2:
        raise ValueError("permanova requires at least two groups")
    if n <= k:
        raise ValueError("permanova requires more segments than groups")

    # Standardise each feature across all segments.
    vectors: list[list[float]] = [[] for _ in range(n)]
    for key in keys:
        values = [float(row[key]) for row in rows]
        mu = safe_mean(values)
        sigma = safe_pstdev(values)
        for i, value in enumerate(values):
            vectors[i].append(zscore(value, mu, sigma))

    total_ss = _within_ss(vectors, labels) + _between_ss(vectors, labels)
    within_obs = _within_ss(vectors, labels)
    between_obs = _between_ss(vectors, labels)

    if total_ss <= 1e-15:
        return PermanovaResult(n, k, permutations, 0.0, 0.0, 1.0, keys)

    if within_obs <= 1e-12:
        pseudo_f = None
        p_value = (0.0 + 1.0) / (permutations + 1.0) if between_obs > 1e-12 else 1.0
        return PermanovaResult(n, k, permutations, pseudo_f, 1.0, p_value, keys)

    pseudo_f_obs = (between_obs / (k - 1)) / (within_obs / (n - k))
    r2 = between_obs / total_ss
    rng = random.Random(seed)
    shuffled = list(labels)
    exceed = 0
    for _ in range(permutations):
        rng.shuffle(shuffled)
        within_perm = _within_ss(vectors, shuffled)
        between_perm = total_ss - within_perm
        if within_perm <= 1e-12:
            f_perm = math.inf if between_perm > 1e-12 else 0.0
        else:
            f_perm = (between_perm / (k - 1)) / (within_perm / (n - k))
        if f_perm >= pseudo_f_obs - 1e-12:
            exceed += 1
    p_value = (exceed + 1.0) / (permutations + 1.0)
    return PermanovaResult(n, k, permutations, pseudo_f_obs, r2, p_value, keys)
