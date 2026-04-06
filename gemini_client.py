import base64
import os
import re
from typing import Any, Dict

import requests


FRUIT_KANNADA_MAP: dict[str, str] = {
    "Apple": "ಸೇಬು",
    "Banana": "ಬಾಳೆಹಣ್ಣು",
    "Orange": "ಕಿತ್ತಳೆ",
    "Mango": "ಮಾವಿನಹಣ್ಣು",
    "Grapes": "ದ್ರಾಕ್ಷಿ",
    "Watermelon": "ಕಲ್ಲಂಗಡಿ",
    "Strawberry": "ಸ್ಟ್ರಾಬೆರಿ",
    "Pineapple": "ಅನಾನಸ್",
    "Papaya": "ಪಪ್ಪಾಯಿ",
    "Guava": "ಪೇರಲ",
    "Pomegranate": "ದಾಳಿಂಬೆ",
    "Kiwi": "ಕಿವಿ",
    "Peach": "ಪೀಚ್",
    "Pear": "ನಾಶಪಾತಿ",
    "Cherry": "ಚೆರ್ರಿ",
    "Plum": "ಪ್ಲಮ್",
    "Avocado": "ಆವಕಾಡೊ",
    "Coconut": "ತೆಂಗಿನಕಾಯಿ",
    "Lemon": "ನಿಂಬೆ",
    "Lime": "ಲೈಂ",
}


PROMPT = (
    "Analyze this fruit image carefully and return ONLY valid JSON (no markdown, no explanation):\n"
    "{\n"
    "  \"fruitName\": \"exact fruit name\",\n"
    "  \"confidence\": 0-100,\n"
    "  \"freshness\": \"Fresh/Slightly Aged/Overripe/Rotten\",\n"
    "  \"freshnessScore\": 0-100,\n"
    "  \"color\": \"describe color\",\n"
    "  \"size\": \"Small/Medium/Large\",\n"
    "  \"ripeness\": \"Unripe/Ripe/Overripe\",\n"
    "  \"defects\": [\"array of visible defects or empty\"],\n"
    "  \"recommendation\": \"one sentence recommendation\"\n"
    "}"
)


class GeminiError(RuntimeError):
    pass


def _extract_text(resp_json: Dict[str, Any]) -> str:
    candidates = resp_json.get("candidates") or []
    if not candidates:
        raise GeminiError(f"No candidates in response: {resp_json}")

    content = candidates[0].get("content") or {}
    parts = content.get("parts") or []
    texts = []
    for p in parts:
        if "text" in p:
            texts.append(p["text"])
    text = "\n".join(texts).strip()
    if not text:
        raise GeminiError(f"Empty text in response: {resp_json}")
    return text


def _parse_json_from_text(text: str) -> Dict[str, Any]:
    # Best-effort: find the first JSON object.
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        raise GeminiError("Failed to find JSON object in model response")

    import json

    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise GeminiError(f"Model returned invalid JSON: {e}") from e


def analyze_fruit_image(image_bytes: bytes, mime_type: str) -> Dict[str, Any]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise GeminiError(
            "Missing GEMINI_API_KEY. Put it in your environment or .env file."
        )

    model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    endpoint = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    )

    b64 = base64.b64encode(image_bytes).decode("utf-8")

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": PROMPT},
                    {"inlineData": {"mimeType": mime_type, "data": b64}},
                ],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 512,
        },
    }

    r = requests.post(endpoint, params={"key": api_key}, json=payload, timeout=60)
    if r.status_code != 200:
        raise GeminiError(f"Gemini API error {r.status_code}: {r.text}")

    resp_json = r.json()
    text = _extract_text(resp_json)
    data = _parse_json_from_text(text)

    fruit_name = str(data.get("fruitName") or "Unknown").strip()
    fruit_kannada = FRUIT_KANNADA_MAP.get(fruit_name, fruit_name)

    # Normalize fields with sane defaults
    defects = data.get("defects")
    if not isinstance(defects, list):
        defects = [] if defects in (None, "") else [str(defects)]

    result = {
        "fruitName": fruit_name,
        "fruitNameKannada": fruit_kannada,
        "confidence": float(data.get("confidence") or 0),
        "freshness": str(data.get("freshness") or "Unknown"),
        "freshnessScore": float(data.get("freshnessScore") or 0),
        "color": str(data.get("color") or "Unknown"),
        "size": str(data.get("size") or "Unknown"),
        "ripeness": str(data.get("ripeness") or "Unknown"),
        "defects": [str(d) for d in defects],
        "recommendation": str(data.get("recommendation") or ""),
    }

    # Clamp numeric fields
    result["confidence"] = max(0.0, min(100.0, result["confidence"]))
    result["freshnessScore"] = max(0.0, min(100.0, result["freshnessScore"]))

    return result
