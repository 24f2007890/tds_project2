import os
import threading
from flask import Flask, request, jsonify
from solver import solve_task

app = Flask(__name__)

# Expected secret (set this in environment before running)
EXPECTED_SECRET = os.getenv("SECRET", "change-me")


@app.route("/quiz", methods=["POST"])
def quiz():
    if not request.is_json:
        return jsonify({"error": "invalid json"}), 400
    data = request.get_json()
    email = data.get("email")
    secret = data.get("secret")
    url = data.get("url")
    if not email or not secret or not url:
        return jsonify({"error": "missing fields"}), 400
    if secret != EXPECTED_SECRET:
        return jsonify({"error": "invalid secret"}), 403

    # Accepted: start a background task to solve the quiz
    thread = threading.Thread(target=solve_task, args=(email, secret, url), daemon=True)
    thread.start()

    return jsonify({"status": "accepted"}), 200


@app.route("/solve", methods=["POST"])
def solve():
    # alias for compatibility with clients using /solve
    return quiz()

if __name__ == "__main__":
    port = int(os.getenv("PORT", "8000"))
    app.run(host="0.0.0.0", port=port)
