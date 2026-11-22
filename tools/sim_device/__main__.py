"""CLI entry point for the simulated device."""

import argparse
import logging
from tools.sim_device.scenarios import SCENARIOS
from tools.sim_device.sim_device import SimDevice

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [sim] %(message)s",
    datefmt="%H:%M:%S"
)


def main():
    parser = argparse.ArgumentParser(description="Secure IoT Irrigation System - Device Simulator")
    parser.add_argument("--dev", default="dev-001", help="Device identifier (default: dev-001)")
    parser.add_argument("--seed", type=int, default=1, help="Random seed for deterministic physics (default: 1)")
    parser.add_argument("--scenario", default="normal", choices=list(SCENARIOS.keys()), help="Initial scenario condition")
    parser.add_argument("--minutes", type=float, default=30.0, help="Duration in simulated minutes (default: 30)")
    parser.add_argument("--speed", type=int, default=1, help="Simulation time acceleration factor (default: 1)")
    parser.add_argument("--fault", default=None, help="Inject fault: e.g. stuck:soil, spike:temp, oor:hum, missing:lux")
    parser.add_argument("--host", default=None, help="MQTT broker host")
    parser.add_argument("--port", type=int, default=None, help="MQTT broker port")
    parser.add_argument("--no-tls", action="store_true", help="Connect via plaintext MQTT (default: TLS)")

    args = parser.parse_args()

    sim = SimDevice(
        dev_id=args.dev,
        seed=args.seed,
        scenario=args.scenario,
        speed=args.speed,
        fault=args.fault,
        broker_host=args.host,
        broker_port=args.port,
        use_tls=not args.no_tls
    )
    sim.run(minutes=args.minutes)


if __name__ == "__main__":
    main()
