# DHT11 sensor reader using Adafruit_DHT; compatible with Python 3.5.
import Adafruit_DHT


class DHT11Reader(object):
    def __init__(self, gpio_pin):
        self.sensor_type = Adafruit_DHT.DHT11
        self.gpio_pin = int(gpio_pin)

    def read(self):
        # read_retry returns (humidity, temperature)
        humidity, temperature = Adafruit_DHT.read_retry(
            self.sensor_type, self.gpio_pin, retries=5, delay_seconds=2
        )
        if humidity is None or temperature is None:
            return None, None
        return float(temperature), float(humidity)

