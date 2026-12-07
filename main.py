#!/usr/bin/env python3.5
# GreenSense live controller - Python 3.5 compatible

import argparse
import os
import sys
import time
import csv
import math
from datetime import datetime
from scripts.thingspeak_uploader import upload_moisture_data

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from scripts.moisture_prediction import MoisturePredictor
from scripts.greensense_logic import (
    calculate_target,
    decide_action,
    calculate_water
)
MODEL_DIR = os.path.join(PROJECT_ROOT, "model")
if MODEL_DIR not in sys.path:
    sys.path.insert(0, MODEL_DIR)

from random_forest_predictor import RandomForestPredictor

LR_MODEL_FILE = os.path.join(
    PROJECT_ROOT, "model", "moisture_model.json"
)
RF_MODEL_FILE = os.path.join(
    PROJECT_ROOT, "model", "random_forest_model.bin"
)
LOG_FILE = os.path.join(
    PROJECT_ROOT, "output", "live_model_comparison.csv"
)

INITIAL_WASTE_KG = 5.0


def ensure_directories():
    for folder in ("output", "model", "scripts"):
        path = os.path.join(PROJECT_ROOT, folder)
        if not os.path.isdir(path):
            os.makedirs(path)


def calculate_compression(actual, target):
    """Use the same theoretical mass/volume formulas as the dataset pipeline."""

    invalid = (
        not math.isfinite(actual)
        or not math.isfinite(target)
        or actual < 0.0
        or actual >= 100.0
        or target < 0.0
        or target >= 100.0
    )

    if invalid:
        return {
            "final_mass": float("nan"),
            "water_removed": float("nan"),
            "water_added": float("nan"),
            "volume_reduction": float("nan"),
            "compression_ratio": float("nan"),
            "final_height": float("nan"),
            "final_sensor_distance": float("nan")
        }
    if actual <= target:
        return {
            "final_mass": float("nan"),
            "water_removed": float("nan"),
            "water_added": float("nan"),
            "volume_reduction": float("nan"),
            "compression_ratio": float("nan"),
            "final_height": float("nan"),
            "final_sensor_distance": float("nan")
        }
    dry_matter = INITIAL_WASTE_KG * (1.0 - actual / 100.0)
    final_mass = dry_matter / (1.0 - target / 100.0)

    current_water = INITIAL_WASTE_KG - dry_matter
    target_water = final_mass - dry_matter

    water_added = max(target_water - current_water, 0.0)
    water_removed = max(current_water - target_water, 0.0)

    initial_volume = math.pi * (20.0 / 2.0) ** 2 * 30.0
    final_volume = initial_volume * final_mass / INITIAL_WASTE_KG

    volume_reduction = initial_volume - final_volume
    compression_ratio = (
        initial_volume / final_volume if final_volume else float("nan")
    )
    final_height = 30.0 * final_mass / INITIAL_WASTE_KG
    final_sensor_distance = 10.0 + (30.0 - final_height)

    return {
        "final_mass": final_mass,
        "water_removed": water_removed,
        "water_added": water_added,
        "volume_reduction": volume_reduction,
        "compression_ratio": compression_ratio,
        "final_height": final_height,
        "final_sensor_distance": final_sensor_distance
    }


def evaluate_model(model_name, moisture, target):
    result = decide_action(moisture, target)

    water_ml, pump_seconds = calculate_water(
        moisture,
        target,
        result["decision"]
    )

    compression = calculate_compression(moisture, target)

    return {
        "model": model_name,
        "moisture": moisture,
        "target": target,
        "status": result["status"],
        "decision": result["decision"],
        "water_ml": water_ml,
        "pump_seconds": pump_seconds,
        "compression": compression
    }


def print_model_result(result):
    print("")
    print("--- %s ---" % result["model"])
    print("Predicted moisture: %.3f %%" % result["moisture"])
    print("Calculated target: %.3f %%" % result["target"])
    print("Status: " + result["status"])
    print("Decision: " + result["decision"])
    print("Water estimate: %.2f mL" % result["water_ml"])
    print("Estimated pump runtime: %.2f seconds" % result["pump_seconds"])

    compression = result["compression"]
    print("Theoretical final mass: %.3f kg" % compression["final_mass"])
    print("Theoretical water removed: %.3f kg" % compression["water_removed"])
    print("Theoretical volume reduction: %.3f cm3" %
          compression["volume_reduction"])
    print("Theoretical final height: %.3f cm" % compression["final_height"])
    print("Theoretical sensor distance: %.3f cm" %
          compression["final_sensor_distance"])


def append_log(timestamp, temperature, humidity, target, lr, rf):
    new_file = not os.path.exists(LOG_FILE)

    with open(LOG_FILE, "a") as handle:
        writer = csv.writer(handle)

        if new_file:
            writer.writerow([
                "Timestamp",
                "Temperature_C",
                "Humidity_percent",
                "Target_Moisture_percent",

                "LR_Predicted_Moisture",
                "LR_Status",
                "LR_Decision",
                "LR_Water_ml",
                "LR_Pump_runtime_sec",
                "LR_Final_mass_kg",
                "LR_Water_removed_kg",
                "LR_Volume_reduction_cm3",
                "LR_Compression_ratio",
                "LR_Final_height_cm",
                "LR_Final_sensor_distance_cm",

                "RF_Predicted_Moisture",
                "RF_Status",
                "RF_Decision",
                "RF_Water_ml",
                "RF_Pump_runtime_sec",
                "RF_Final_mass_kg",
                "RF_Water_removed_kg",
                "RF_Volume_reduction_cm3",
                "RF_Compression_ratio",
                "RF_Final_height_cm",
                "RF_Final_sensor_distance_cm"
            ])

        lr_comp = lr["compression"]
        rf_comp = rf["compression"]

        writer.writerow([
            timestamp,
            temperature,
            humidity,
            target,

            lr["moisture"],
            lr["status"],
            lr["decision"],
            lr["water_ml"],
            lr["pump_seconds"],
            lr_comp["final_mass"],
            lr_comp["water_removed"],
            lr_comp["volume_reduction"],
            lr_comp["compression_ratio"],
            lr_comp["final_height"],
            lr_comp["final_sensor_distance"],

            rf["moisture"],
            rf["status"],
            rf["decision"],
            rf["water_ml"],
            rf["pump_seconds"],
            rf_comp["final_mass"],
            rf_comp["water_removed"],
            rf_comp["volume_reduction"],
            rf_comp["compression_ratio"],
            rf_comp["final_height"],
            rf_comp["final_sensor_distance"]
        ])


def run_live(args):
    from scripts.sensor_reader import DHT11Reader

    ensure_directories()

    for model_file in (LR_MODEL_FILE, RF_MODEL_FILE):
        if not os.path.isfile(model_file):
            print("Required model file not found: " + model_file)
            return 2

    print("Loading Linear Regression model...")
    lr_predictor = MoisturePredictor(LR_MODEL_FILE)

    print("Loading Random Forest model...")
    rf_predictor = RandomForestPredictor(RF_MODEL_FILE)

    sensor = DHT11Reader(args.gpio)

    print("")
    print("GreenSense live mode started.")
    print("Press Ctrl+C to stop.")
    print("DHT11 BCM GPIO: " + str(args.gpio))
    print("Both models will be evaluated independently.")
    print("Pump output is NOT controlled by this program.")
    print("Compression values are theoretical calculations only.")

    try:
        while True:
            temperature, humidity = sensor.read()

            if temperature is None or humidity is None:
                print("DHT11 read failed; retrying.")
                time.sleep(args.interval)
                continue

            temperature = float(temperature)
            humidity = float(humidity)

            # Run both exported models using the same sensor readings.
            lr_moisture = float(
                lr_predictor.predict(temperature, humidity)
            )
            rf_moisture = float(
                rf_predictor.predict_one(temperature, humidity)
            )

            # Calculate the dynamic target once for this sensor reading.
            target = float(calculate_target(temperature, humidity))

            lr_result = evaluate_model(
                "Linear Regression", lr_moisture, target
            )
            rf_result = evaluate_model(
                "Random Forest", rf_moisture, target
            )

            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

            print("")
            print("========================================")
            print("Time: " + timestamp)
            print("Temperature: %.1f C" % temperature)
            print("Humidity: %.1f %%" % humidity)
            print("Calculated target: %.3f %%" % target)

            print_model_result(lr_result)
            print_model_result(rf_result)
            upload_moisture_data(
                lr_moisture=lr_moisture,
                rf_moisture=rf_moisture
            )
            append_log(
                timestamp,
                temperature,
                humidity,
                target,
                lr_result,
                rf_result
            )

            time.sleep(args.interval)

    except KeyboardInterrupt:
        print("\nGreenSense stopped.")

    return 0


def main():
    parser = argparse.ArgumentParser(
        description="GreenSense Raspberry Pi live controller"
    )

    parser.add_argument(
        "--gpio",
        type=int,
        default=4,
        help="BCM GPIO connected to DHT11 DATA (default: 4)"
    )

    parser.add_argument(
        "--interval",
        type=int,
        default=5,
        help="Seconds between sensor readings (default: 5)"
    )

    args = parser.parse_args()

    if args.interval < 1:
        parser.error("--interval must be at least 1 second")

    return run_live(args)


if __name__ == "__main__":
    sys.exit(main())
