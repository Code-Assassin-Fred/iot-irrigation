"""Named environmental scenarios for testing and simulation."""

SCENARIOS = {
    "normal": {
        "soil_pct": 55.0,
        "temp_c": 22.0,
        "hum_pct": 60.0,
        "lux": 15000.0,
        "lvl_mm": 100.0,
        "time_hours": 10.0
    },
    "dry_hot_lowhum": {
        "soil_pct": 28.0,
        "temp_c": 33.0,
        "hum_pct": 30.0,
        "lux": 25000.0,
        "lvl_mm": 100.0,
        "time_hours": 13.0
    },
    "dry_cool_humid": {
        "soil_pct": 31.0,
        "temp_c": 18.0,
        "hum_pct": 85.0,
        "lux": 5000.0,
        "lvl_mm": 100.0,
        "time_hours": 8.0
    },
    "wet_hot": {
        "soil_pct": 60.0,
        "temp_c": 34.0,
        "hum_pct": 35.0,
        "lux": 22000.0,
        "lvl_mm": 100.0,
        "time_hours": 14.0
    },
    "borderline": {
        "soil_pct": 32.0,
        "temp_c": 31.0,
        "hum_pct": 35.0,
        "lux": 22000.0,
        "lvl_mm": 100.0,
        "time_hours": 12.0
    }
}
