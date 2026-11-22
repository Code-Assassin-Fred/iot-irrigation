"""Fuzz testing for the pipeline (U17).

Streams 10,000 malformed, mutated, and random byte inputs through pipeline.process().
Verifies zero unhandled crashes and that no rogue actuator command is ever authorised.
"""

import json
import os
import random
import time
import pytest
from central.pipeline import Pipeline


def mutate_dict(rng: random.Random, base: dict) -> bytes:
    mutated = dict(base)
    mutation_type = rng.choice(["drop_key", "change_type", "huge_number", "corrupt_json", "unicode"])
    if mutation_type == "drop_key":
        k = rng.choice(list(mutated.keys()))
        del mutated[k]
        return json.dumps(mutated).encode("utf-8")
    elif mutation_type == "change_type":
        k = rng.choice(list(mutated.keys()))
        mutated[k] = rng.choice([None, "string", [1, 2, 3], True])
        return json.dumps(mutated).encode("utf-8")
    elif mutation_type == "huge_number":
        k = rng.choice(["soil", "temp", "hum", "ts", "boot", "seq"])
        mutated[k] = 10**18
        return json.dumps(mutated).encode("utf-8")
    elif mutation_type == "unicode":
        mutated["dev"] = "\u0000\uffff\u2603" * 10
        return json.dumps(mutated).encode("utf-8")
    else:
        # Corrupt JSON string
        s = json.dumps(mutated)
        idx = rng.randint(0, len(s) - 1)
        return (s[:idx] + "{" + s[idx + 1:]).encode("utf-8")


def test_fuzz_10000_payloads_zero_crashes(tmp_db, valid_telemetry):
    pipeline = Pipeline(db_path=tmp_db)
    rng = random.Random(1337)
    now = 1700000000.0

    for i in range(10000):
        if rng.random() < 0.4:
            # Completely random raw byte sequences
            length = rng.randint(0, 256)
            payload = os.urandom(length)
        else:
            # Mutated semi-structured payloads
            payload = mutate_dict(rng, valid_telemetry)

        topic = rng.choice([
            "irrigation/dev-001/telemetry",
            "irrigation/unknown-dev/telemetry",
            "irrigation//telemetry",
            "garbage/topic"
        ])

        try:
            res = pipeline.process(topic, payload, now=now)
            # HARD SECURITY ASSERTION: No invalid/mutated fuzz message may EVER authorise a pump command
            assert res.command is None
        except Exception as exc:
            pytest.fail(f"Pipeline crashed on iteration {i} with payload {payload!r}: {exc}")
