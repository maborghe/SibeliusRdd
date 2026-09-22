from flask import Flask, jsonify, request

app = Flask(__name__)

PLACES = {
    "haemenlinna": "Hämeenlinna is a city in the Kanta-Häme region of Finland, and the birthplace of Jean Sibelius.",
    "helsinki": "Helsinki is the capital and most populous city of Finland.",
}


@app.route("/search", methods=["POST"])
def search():
    query = request.args.get("query", "")
    match = next((name for name in PLACES if name.lower() == query.lower()), None)
    return jsonify({"name": query, "info": PLACES.get(match)})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
