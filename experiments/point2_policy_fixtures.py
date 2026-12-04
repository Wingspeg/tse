#!/usr/bin/env python3
"""Valid policy fixtures and distribution assertions for point-2 comparisons.

The filtered Scenario built by point1_scheduler.apply carries
deterministic={'rpdb': [], 'obs': []}, so deterministic_policy() on it returns
an all-zero matrix (not a distribution). Comparisons must never ingest such a
policy: build a proper deterministic baseline here and assert every candidate.
"""
import numpy as np


def proper_deterministic(scenario):
    """One-point distribution per secret: cheapest action in the filtered support."""
    p = np.zeros((4, len(scenario.actions)), dtype=float)
    for z, support in enumerate(scenario.supports):
        if not support:
            raise ValueError(f'empty support for z={z}')
        best = min(support, key=lambda a: (scenario.actions[a].cost, a))
        p[z, best] = 1.0
    return p


def assert_proper(scenario, policy, tol=1e-9):
    """Raise if policy is not a distribution supported on each filtered support."""
    p = np.asarray(policy, dtype=float)
    if p.shape != (4, len(scenario.actions)):
        raise ValueError(f'bad shape {p.shape}')
    if np.any(p < -tol):
        raise ValueError('negative probability')
    for z, support in enumerate(scenario.supports):
        row_sum = float(p[z].sum())
        if abs(row_sum - 1.0) > tol:
            raise ValueError(f'z={z} row sum {row_sum} != 1')
        outside = float(p[z].sum() - p[z, list(support)].sum())
        if outside > tol:
            raise ValueError(f'z={z} mass {outside} outside filtered support')


def checked_candidates(scenario, policies):
    """Assert every candidate is a proper distribution; return them unchanged."""
    for index, policy in enumerate(policies):
        try:
            assert_proper(scenario, policy)
        except ValueError as exc:
            raise ValueError(f'candidate #{index} invalid: {exc}') from exc
    return policies
