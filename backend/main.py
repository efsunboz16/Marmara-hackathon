"""FastAPI iskeleti. Konu belli olunca endpoint'ler AGENTS.md'deki API sözleşmesine göre eklenir."""

import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

app = FastAPI(title="Marmara Hackathon API")

# Frontend'in (Vite: localhost:5173) backend'e istek atabilmesi için.
# Farklı adresler gerekirse .env'de virgülle ayırarak yaz.
origins = [
    o.strip()
    for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}
