import os

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes.datasets import router as datasets_router
from routes.experiments import router as experiments_router
from routes.models import router as models_router
from routes.users import router as users_router

load_dotenv()

frontend_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", "").split(",")
    if origin.strip()
]

if not frontend_origins:
    raise RuntimeError("FRONTEND_ORIGINS is missing from backend/.env")

app = FastAPI()


@app.get("/health")
def health_check():
    return {"status": "ok"}


app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Content-Disposition"],
)

app.include_router(users_router)
app.include_router(datasets_router)
app.include_router(experiments_router)
app.include_router(models_router)
