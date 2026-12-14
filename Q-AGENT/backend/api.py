"""Q-AGENT API entry point (Member 3).

Run:  uvicorn backend.api:app --reload --port 8000
All routes and settings are documented in backend/server/app.py.
"""
import logging

from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
for noisy in ("qiskit", "stevedore", "httpx", "httpx2", "httpcore", "google_genai", "openai"):
    logging.getLogger(noisy).setLevel(logging.WARNING)

from backend.server.app import create_app  # noqa: E402

app = create_app()
