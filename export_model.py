
import joblib
import json

# Load the existing trained model
model = joblib.load("linear_regression_model.joblib")

# Verify model type
print("Model type:", type(model).__name__)

# Extract model parameters
model_data = {
    "model_type": "LinearRegression",
    "features": ["Temperature", "Humidity"],
    "intercept": float(model.intercept_),
    "coefficients": [
        float(value) for value in model.coef_
    ]
}

# Save as JSON
with open("moisture_model.json", "w") as file:
    json.dump(model_data, file, indent=4)

print("\nJSON model exported successfully!")
print(json.dumps(model_data, indent=4))
