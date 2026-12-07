# Project formulas retained from the reviewed GreenSense scripts.
DYNAMIC_INTERCEPT = 55.9938
DYNAMIC_TEMP_COEF = -0.3536
DYNAMIC_HUMIDITY_COEF = 0.1800

INITIAL_WASTE_KG = 5.0
PUMP_FLOW_RATE_ML_SEC = 66.67
WATER_DENSITY_KG_PER_L = 1.0
DECISION_TOLERANCE = 0.01


def calculate_target(temperature, humidity):
    return (
        DYNAMIC_INTERCEPT
        + DYNAMIC_TEMP_COEF * float(temperature)
        + DYNAMIC_HUMIDITY_COEF * float(humidity)
    )


def decide_action(actual_moisture, target_moisture):
    actual = float(actual_moisture)
    target = float(target_moisture)

    if actual < 0.0 or actual > 100.0 or target < 0.0 or target >= 100.0:
        return {
            "status": "INVALID_INPUT",
            "decision": "CHECK DATASET",
            "water": "NO",
            "compression": "NO"
        }

    if abs(actual - target) <= DECISION_TOLERANCE:
        return {
            "status": "TARGET_REACHED",
            "decision": "NO ACTION",
            "water": "NO",
            "compression": "NO"
        }
    if actual < target:
        return {
            "status": "LOW",
            "decision": "WATER REQUIRED",
            "water": "YES",
            "compression": "NO"
        }
    return {
        "status": "EXCESS_MOISTURE",
        "decision": "COMPRESSION PROPOSED",
        "water": "NO",
        "compression": "YES"
    }


def calculate_water(actual_moisture, target_moisture, decision):
    actual = float(actual_moisture)
    target = float(target_moisture)
    if decision != "WATER REQUIRED":
        return 0.0, 0.0
    if actual < 0.0 or actual >= 100.0 or target < 0.0 or target >= 100.0:
        return 0.0, 0.0

    initial_water = INITIAL_WASTE_KG * actual / 100.0
    dry_matter = INITIAL_WASTE_KG - initial_water
    water_to_add_kg = max(
        dry_matter * (target - actual) / (100.0 - target), 0.0
    )
    water_ml = water_to_add_kg * 1000.0 / WATER_DENSITY_KG_PER_L
    pump_seconds = water_ml / PUMP_FLOW_RATE_ML_SEC
    return water_ml, pump_seconds

