import os

import requests
from flask import Flask, jsonify

app = Flask(__name__)

FINLAND_SERVICE_URL = os.environ.get("FINLAND_SERVICE_URL", "http://finland/search")

LIFE_EVENTS = [
    {"date": "1865", "description": "Born on 8 December in Hämeenlinna, Finland.", "refs": ["haemenlinna"]},
    {"date": "1885", "description": "Begins studying law at the Imperial Alexander University, but soon switches to music at the Helsinki Music Institute.", "refs": ["helsinki"]},
    {"date": "1889–1891", "description": "Continues his studies in Berlin and Vienna."},
    {"date": "1892", "description": "Premieres the symphonic poem Kullervo; marries Aino Järnefelt."},
    {"date": "1899", "description": "Composes Finlandia, which becomes a symbol of Finnish national identity."},
    {"date": "1900", "description": "The Helsinki Philharmonic performs his works on a European tour, bringing him international recognition.", "refs": ["helsinki"]},
    {"date": "1904", "description": "Moves to the villa Ainola in Järvenpää, his home for the rest of his life.", "refs": ["ainola", "jaervenpaeae"]},
    {"date": "1914", "description": "Visits the United States, conducting his own works."},
    {"date": "1915–1919", "description": "Composes and revises his Fifth Symphony."},
    {"date": "1926", "description": "Completes the tone poem Tapiola, one of his last major orchestral works."},
    {"date": "1929", "description": "Stops composing publicly, entering a long period of silence known as the \"Silence of Ainola\".", "refs": ["ainola"]},
    {"date": "1957", "description": "Dies on 20 September at Ainola, aged 91.", "refs": ["ainola"]},
]


def resolve_ref(ref):
    response = requests.post(FINLAND_SERVICE_URL, params={"query": ref})
    response.raise_for_status()
    return response.json()


@app.route("/life/events", methods=["GET"])
def get_life_events():
    events = [
        {
            "date": event["date"],
            "description": event["description"],
            "refs": [resolve_ref(ref) for ref in event.get("refs", [])],
        }
        for event in LIFE_EVENTS
    ]
    return jsonify(events)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
