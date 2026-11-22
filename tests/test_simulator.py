"""Tests for the simulated device and physics model (U15)."""

import pytest
from tools.sim_device.physics import PhysicsModel
from tools.sim_device.scenarios import SCENARIOS


def test_determinism_same_seed_produces_identical_trajectory():
    model1 = PhysicsModel("normal", seed=42, speed=1)
    model2 = PhysicsModel("normal", seed=42, speed=1)

    traj1 = [model1.step(10.0) for _ in range(50)]
    traj2 = [model2.step(10.0) for _ in range(50)]

    for s1, s2 in zip(traj1, traj2):
        assert s1["soil_pct"] == s2["soil_pct"]
        assert s1["temp_c"] == s2["temp_c"]
        assert s1["hum_pct"] == s2["hum_pct"]


def test_different_seeds_produce_different_trajectories():
    model1 = PhysicsModel("normal", seed=10, speed=1)
    model2 = PhysicsModel("normal", seed=20, speed=1)

    traj1 = [model1.step(10.0) for _ in range(20)]
    traj2 = [model2.step(10.0) for _ in range(20)]

    diffs = [abs(s1["temp_c"] - s2["temp_c"]) for s1, s2 in zip(traj1, traj2)]
    assert sum(diffs) > 0.01


def test_all_scenarios_valid():
    required = ["normal", "dry_hot_lowhum", "dry_cool_humid", "wet_hot", "borderline"]
    for s in required:
        assert s in SCENARIOS
        cond = SCENARIOS[s]
        assert 0 <= cond["soil_pct"] <= 100
        assert -10 <= cond["temp_c"] <= 60
