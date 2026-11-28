"""CLI entry point for the device simulator."""

import argparse
import logging
from tools.sim_device.sim_device import ReducedSimDevice

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [sim] %(message)s",
    datefmt="%H:%M:%S"
)


def main():
    parser = argparse.ArgumentParser(description="ESP32 Smart Irrigation Device Simulator")
    parser.add_argument("--soil", type=float, default=25.0, help="Initial soil moisture percentage (e.g. 25.0 for dry)")
    parser.add_argument("--duration", type=float, default=60.0, help="Simulation duration in seconds")
    parser.add_argument("--host", default="localhost", help="MQTT broker host")
    parser.add_argument("--port", type=int, default=1883, help="MQTT broker port")
    args = parser.parse_args()

    sim = ReducedSimDevice(
        initial_soil_pct=args.soil,
        broker_host=args.host,
        broker_port=args.port
    )
    sim.run(duration_s=args.duration)


if __name__ == "__main__":
    main()
