import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from gemini_client import analyze_fruit_image
from storage import DataStore

from dotenv import load_dotenv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(dotenv_path=BASE_DIR / ".env", override=True)

DATA_PATH = BASE_DIR / "data" / "store.json"

app = Flask(
    __name__,
    static_folder=str(BASE_DIR / "static"),
    template_folder=str(BASE_DIR / "templates"),
)

# Flask session secret
app.secret_key = os.getenv("FLASK_SECRET_KEY") or os.urandom(32)

# JSON store for users + detection history
store = DataStore(DATA_PATH)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def current_username() -> str | None:
    return session.get("username")


def require_login():
    username = current_username()
    if not username:
        return None, (jsonify({"error": "Not authenticated"}), 401)
    if not store.user_exists(username):
        session.pop("username", None)
        return None, (jsonify({"error": "Session invalid"}), 401)
    return username, None


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/api/me")
def api_me():
    return jsonify({"user": current_username()})


@app.post("/api/register")
def api_register():
    payload = request.get_json(silent=True) or {}
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    if len(username) < 3:
        return jsonify({"error": "Username must be at least 3 characters"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    if store.user_exists(username):
        return jsonify({"error": "Username already exists"}), 409

    store.create_user(
        username=username,
        password_hash=generate_password_hash(password),
        created_at=now_iso(),
    )

    session["username"] = username
    return jsonify({"ok": True, "user": username})


@app.post("/api/login")
def api_login():
    payload = request.get_json(silent=True) or {}
    username = (payload.get("username") or "").strip()
    password = payload.get("password") or ""

    if not username or not password:
        return jsonify({"error": "Username and password are required"}), 400

    user = store.get_user(username)
    if not user:
        return jsonify({"error": "Invalid username or password"}), 401

    if not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid username or password"}), 401

    session["username"] = username
    return jsonify({"ok": True, "user": username})


@app.post("/api/logout")
def api_logout():
    session.pop("username", None)
    return jsonify({"ok": True})


@app.post("/api/detect")
def api_detect():
    username, err = require_login()
    if err:
        return err

    if "image" not in request.files:
        return jsonify({"error": "Missing file field: image"}), 400

    file = request.files["image"]
    if not file.filename:
        return jsonify({"error": "No file selected"}), 400

    mime_type = file.mimetype or "application/octet-stream"
    image_bytes = file.read()

    if not image_bytes:
        return jsonify({"error": "Empty file"}), 400

    try:
        result = analyze_fruit_image(image_bytes=image_bytes, mime_type=mime_type)
    except Exception as e:
        # Avoid leaking secrets; return safe message.
        return jsonify({"error": str(e)}), 500

    record = {
        "id": str(uuid.uuid4()),
        "created_at": now_iso(),
        "fruit_name": result["fruitName"],
        "fruit_name_kannada": result.get("fruitNameKannada", result["fruitName"]),
        "confidence": result["confidence"],
        "freshness": result["freshness"],
        "freshness_score": result["freshnessScore"],
        "color": result["color"],
        "size": result["size"],
        "ripeness": result["ripeness"],
        "defects": result.get("defects", []),
        "recommendation": result["recommendation"],
    }

    store.add_detection(username, record)

    # Return the same shape the frontend uses
    return jsonify(
        {
            "id": record["id"],
            "created_at": record["created_at"],
            "fruitName": record["fruit_name"],
            "fruitNameKannada": record["fruit_name_kannada"],
            "confidence": record["confidence"],
            "freshness": record["freshness"],
            "freshnessScore": record["freshness_score"],
            "color": record["color"],
            "size": record["size"],
            "ripeness": record["ripeness"],
            "defects": record["defects"],
            "recommendation": record["recommendation"],
        }
    )


@app.get("/api/history")
def api_history():
    username, err = require_login()
    if err:
        return err

    detections = store.get_detections(username)

    # newest first
    detections_sorted = sorted(detections, key=lambda d: d.get("created_at", ""), reverse=True)

    return jsonify(
        [
            {
                "id": d.get("id"),
                "created_at": d.get("created_at"),
                "fruitName": d.get("fruit_name"),
                "fruitNameKannada": d.get("fruit_name_kannada"),
                "confidence": d.get("confidence"),
                "freshness": d.get("freshness"),
                "freshnessScore": d.get("freshness_score"),
                "color": d.get("color"),
                "size": d.get("size"),
                "ripeness": d.get("ripeness"),
                "defects": d.get("defects", []),
                "recommendation": d.get("recommendation"),
            }
            for d in detections_sorted
        ]
    )


@app.delete("/api/history/<det_id>")
def api_delete_history_item(det_id: str):
    username, err = require_login()
    if err:
        return err

    deleted = store.delete_detection(username, det_id)
    if not deleted:
        return jsonify({"error": "Not found"}), 404
    return jsonify({"ok": True})


@app.post("/api/history/clear")
def api_clear_history():
    username, err = require_login()
    if err:
        return err

    store.clear_history(username)
    return jsonify({"ok": True})


@app.errorhandler(404)
def not_found(_):
    # SPA-style: serve index.html for unknown paths so refresh works.
    if request.path.startswith("/api/"):
        return jsonify({"error": "Not found"}), 404
    return render_template("index.html"), 200


if __name__ == "__main__":
    # For local dev
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")), debug=True)
