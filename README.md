# FruitVision AI (Refactored)

This is a clean, minimal version of the original Fruit Detection app:

- **Backend:** Flask only
- **Frontend:** plain HTML/CSS/JS (no React/Vite)
- **Auth:** username/password with Flask sessions
- **Storage:** single local **JSON** file (`data/store.json`) for users + detection history (no database)
- **Fruit analysis:** Google Gemini **API key lives only on the server**

## 1) Setup

```bash
python -m venv .venv
# Windows:
# .venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Create an `.env` file (copy from `.env.example`) and set your API key:

```bash
cp .env.example .env
# edit .env and put your real GEMINI_API_KEY
```

## 2) Run

```bash
python app.py
```

Open:

- http://127.0.0.1:5000

## 3) What gets stored

All users + history are stored in:

- `data/store.json`

If you want to reset everything, stop the server and delete `data/store.json`.

## 4) API Endpoints (for the frontend)

- `POST /api/register` `{username, password}`
- `POST /api/login` `{username, password}`
- `POST /api/logout`
- `GET /api/me`
- `POST /api/detect` (multipart form-data: `image=<file>`)
- `GET /api/history`
- `DELETE /api/history/<id>`

---

### Notes
- This keeps the original app intent: **detect fruit + freshness** and store history per user.
- The previous codebase used FastAPI + SQLite + a React build. Those are intentionally removed.
