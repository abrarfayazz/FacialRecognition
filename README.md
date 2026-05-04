# Facial Recognition System

A full-stack facial recognition and attendance tracking project for classroom attendace with a Flask backend and React frontend.

## Tech Stack

- Backend: Flask, SQLite, OpenCV, InsightFace
- Frontend: React, Vite, Tailwind CSS

## Project Structure

```text
Facial_Recognition/
├── backend/
│   ├── init_db.py
│   ├── requirements.txt
│   └── src/
├── frontend/
│   ├── package.json
│   └── src/
├── install.sh
└── check_servers.sh
```

## Setup

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python init_db.py
python src/main.py
```

The backend runs on `http://localhost:5001`.

### 2. Frontend

```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

The frontend runs on `http://localhost:5173`.

## Environment Variables

### Backend

- `SECRET_KEY`: Flask secret key
- `DATABASE_PATH`: Optional custom SQLite database path
- `PORT`: Backend port, default `5001`
- `FLASK_DEBUG`: Set to `true` only for local debugging

### Frontend

- `VITE_API_BASE_URL`: Backend API base URL, default `http://localhost:5001/api`

## Notes Before Uploading to GitHub

- Generated files such as `node_modules`, local databases, uploads, and results are ignored.
- Copy `frontend/.env.example` to `frontend/.env` for local development.
- Do not commit personal dataset images or generated attendance outputs unless you intentionally want them in the repository.
