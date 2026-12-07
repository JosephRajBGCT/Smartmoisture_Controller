
import os
import time
import urllib.request
import urllib.parse
import urllib.error

THINGSPEAK_WRITE_KEY = os.environ.get(
   "THINGSPEAK_WRITE_KEY", "QYW17IXCE38R8Z8V"
)

THINGSPEAK_URL = "https://api.thingspeak.com/update"

# ThingSpeak Free license: minimum 15 seconds between updates
MIN_UPLOAD_INTERVAL = 15

_last_upload_time = 0


def upload_moisture_data(
        lr_moisture,
        rf_moisture):

    global _last_upload_time

    if not THINGSPEAK_WRITE_KEY:
        print("ThingSpeak Write API Key is not configured.")
        return False

    current_time = time.time()

    if current_time - _last_upload_time < MIN_UPLOAD_INTERVAL:
        return False

    data = {
        "api_key": THINGSPEAK_WRITE_KEY,
        "field1": lr_moisture,
        "field2": rf_moisture
    }

    encoded_data = urllib.parse.urlencode(data).encode("utf-8")

    request = urllib.request.Request(
        THINGSPEAK_URL,
        data=encoded_data
    )

    # Record attempt time to prevent rapid retries after network errors.
    _last_upload_time = current_time

    try:
        response = urllib.request.urlopen(
            request,
            timeout=10
        )

        result = response.read().decode("utf-8").strip()
        response.close()

        if result and result != "0":
            print("ThingSpeak upload successful. Entry ID:", result)
            return True

        print("ThingSpeak rejected the update.")
        return False

    except urllib.error.HTTPError as error:
        print("ThingSpeak HTTP error:", error.code)
        return False

    except urllib.error.URLError as error:
        print("ThingSpeak connection error:", error.reason)
        return False

    except Exception as error:
        print("ThingSpeak upload error:", str(error))
        return False

