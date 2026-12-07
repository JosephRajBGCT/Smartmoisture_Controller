
import json


class MoisturePredictor(object):

    def __init__(self, model_file):

        with open(model_file, "r") as handle:
            self.model = json.load(handle)

        features = self.model["features"]
        coefficients = self.model["coefficients"]

        if len(features) != len(coefficients):
            raise ValueError("Feature and coefficient count mismatch")

        if features != ["Temperature", "Humidity"]:
            raise ValueError("Unexpected model feature order")

        self.intercept = float(self.model["intercept"])

        self.temperature_coefficient = float(coefficients[0])
        self.humidity_coefficient = float(coefficients[1])

    def predict(self, temperature, humidity):

        predicted_moisture = (
            self.intercept
            + self.temperature_coefficient * float(temperature)
            + self.humidity_coefficient * float(humidity)
        )

        return predicted_moisture

