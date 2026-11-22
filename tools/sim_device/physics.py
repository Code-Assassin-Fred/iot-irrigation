"""Deterministic physics model for the simulated IoT irrigation device."""

import math
import random
from typing import Any, Dict, Optional
from tools.sim_device.scenarios import SCENARIOS


class PhysicsModel:
    """Simulates soil drying, diurnal weather cycles, and pump actuation."""

    def __init__(self, scenario_name: str = "normal", seed: int = 1, speed: int = 1):
        self.scenario = SCENARIOS.get(scenario_name, SCENARIOS["normal"])
        self.rng = random.Random(seed)
        self.speed = max(1, speed)

        self.soil_pct = float(self.scenario["soil_pct"])
        self.temp_c = float(self.scenario["temp_c"])
        self.hum_pct = float(self.scenario["hum_pct"])
        self.lux = float(self.scenario["lux"])
        self.lvl_mm = float(self.scenario["lvl_mm"])
        self.time_hours = float(self.scenario["time_hours"])

        self.pump_on = False
        self.fault_type: Optional[str] = None
        self.fault_sensor: Optional[str] = None
        self.stuck_value: Optional[float] = None

    def set_pump(self, on: bool) -> None:
        self.pump_on = on

    def apply_fault(self, fault_str: Optional[str]) -> None:
        """Parse fault in format 'type:sensor' e.g. 'stuck:soil', 'spike:temp'."""
        if not fault_str:
            self.fault_type = None
            self.fault_sensor = None
            return
        parts = fault_str.split(":", 1)
        self.fault_type = parts[0]
        self.fault_sensor = parts[1] if len(parts) > 1 else "soil"

    def step(self, dt_real_s: float) -> Dict[str, Any]:
        """Advance the physics simulation by dt_real_s seconds.

        Timestamps in real wall-clock time; speed multiplies physical evolution rate.
        """
        dt_min = (dt_real_s * self.speed) / 60.0
        self.time_hours = (self.time_hours + dt_min / 60.0) % 24.0

        # Diurnal temperature cycle: peaks around 15:00, coolest at 03:00
        t_swing = math.sin(2.0 * math.pi * (self.time_hours - 9.0) / 24.0)
        base_temp = float(self.scenario["temp_c"])
        self.temp_c = base_temp + 6.0 * t_swing + self.rng.gauss(0.0, 0.1)

        # Diurnal humidity cycle: inversely correlated with temperature
        base_hum = float(self.scenario["hum_pct"])
        self.hum_pct = base_hum - 15.0 * t_swing + self.rng.gauss(0.0, 0.2)
        self.hum_pct = max(10.0, min(100.0, self.hum_pct))

        # Solar daylight cycle (06:00 to 18:00)
        if 6.0 <= self.time_hours <= 18.0:
            sun_angle = math.sin(math.pi * (self.time_hours - 6.0) / 12.0)
            self.lux = max(0.0, 30000.0 * sun_angle + self.rng.gauss(0.0, 50.0))
        else:
            self.lux = max(0.0, self.rng.gauss(0.0, 2.0))

        # Soil moisture physics: Evaporation
        base_evap = 0.08  # % per minute baseline
        temp_factor = 1.0 + 0.04 * (self.temp_c - 20.0)
        lux_factor = 1.0 + 0.5 * (self.lux / 50000.0)
        hum_factor = 1.0 - (self.hum_pct / 150.0)
        evap_rate = max(0.005, base_evap * temp_factor * lux_factor * hum_factor)

        # Moisture decrease
        noise = self.rng.gauss(0.0, 0.02)
        self.soil_pct = max(0.0, self.soil_pct - (evap_rate * dt_min) + noise)

        # Pump actuation effect
        flags = 0
        if self.pump_on:
            pump_gain_per_s = 4.0  # +4% moisture per second
            self.soil_pct = min(100.0, self.soil_pct + pump_gain_per_s * (dt_real_s * self.speed))
            # Reservoir water drops (lvl_mm increases)
            self.lvl_mm = min(400.0, self.lvl_mm + 0.5 * (dt_real_s * self.speed))

        # Handle Fault Injections
        soil_out = self.soil_pct
        temp_out = self.temp_c
        hum_out = self.hum_pct
        lux_out = self.lux
        lvl_out = self.lvl_mm

        if self.fault_type == "stuck":
            if self.stuck_value is None:
                self.stuck_value = getattr(self, f"{self.fault_sensor}_pct" if hasattr(self, f"{self.fault_sensor}_pct") else f"{self.fault_sensor}_c" if hasattr(self, f"{self.fault_sensor}_c") else self.fault_sensor, 50.0)
            if self.fault_sensor == "soil":
                soil_out = self.stuck_value
            elif self.fault_sensor == "temp":
                temp_out = self.stuck_value
            elif self.fault_sensor == "hum":
                hum_out = self.stuck_value
            elif self.fault_sensor == "lux":
                lux_out = self.stuck_value
            elif self.fault_sensor == "lvl":
                lvl_out = self.stuck_value

        elif self.fault_type == "spike":
            if self.fault_sensor == "soil":
                soil_out += 60.0
            elif self.fault_sensor == "temp":
                temp_out += 45.0
            elif self.fault_sensor == "hum":
                hum_out += 60.0
            elif self.fault_sensor == "lux":
                lux_out += 50000.0

        elif self.fault_type == "oor":
            if self.fault_sensor == "soil":
                soil_out = 150.0
            elif self.fault_sensor == "temp":
                temp_out = 95.0
            elif self.fault_sensor == "hum":
                hum_out = 120.0
            elif self.fault_sensor == "lux":
                lux_out = 150000.0
            elif self.fault_sensor == "lvl":
                lvl_out = 500.0

        elif self.fault_type == "missing":
            if self.fault_sensor == "soil":
                soil_out = -1.0
                flags |= (1 << 0)
            elif self.fault_sensor == "temp":
                temp_out = -1.0
                flags |= (1 << 1)
            elif self.fault_sensor == "hum":
                hum_out = -1.0
                flags |= (1 << 1)
            elif self.fault_sensor == "lux":
                lux_out = -1.0
                flags |= (1 << 2)
            elif self.fault_sensor == "lvl":
                lvl_out = -1.0
                flags |= (1 << 3)

        return {
            "soil_pct": max(0.0, min(100.0, soil_out)) if self.fault_type != "oor" else soil_out,
            "temp_c": temp_out,
            "hum_pct": max(0.0, min(100.0, hum_out)) if self.fault_type != "oor" else hum_out,
            "lux": max(0.0, lux_out),
            "lvl_mm": lvl_out,
            "pir": 0,
            "pump": 1 if self.pump_on else 0,
            "flags": flags
        }
