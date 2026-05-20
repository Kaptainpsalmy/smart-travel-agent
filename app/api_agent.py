import os
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.monitor_loop import start_monitoring_background
from app.storage import ensure_data_directories
from app.database import init_db

# After creating the FastAPI app:
init_db()


def _allowed_origins() -> list[str]:
    raw = os.getenv(
        "CORS_ALLOWED_ORIGINS",
        "http://localhost:8501,http://127.0.0.1:8501",
    )
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_data_directories()
    init_db()  

    if os.getenv("ENABLE_PRICE_MONITOR", "true").lower() == "true":
        interval = int(os.getenv("MONITOR_CHECK_INTERVAL", "15"))
        start_monitoring_background(check_interval=interval)

    yield

app = FastAPI(
    title="Smart Travel Agent API",
    description="Backend for flight search, booking, price monitoring, and document Q&A.",
    version="2.1",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins(),
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"],
)

app.include_router(router)


@app.get("/")
def home():
    return {
        "message": "Smart Travel Agent API",
        "endpoints": [
            "POST /api/v1/agent/query",
            "POST /api/v1/search-flight",
            "POST /api/v1/book-flight",
            "POST /api/v1/monitor-price",
            "POST /api/v1/weather",
            "POST /api/v1/upload-document",
            "POST /api/v1/ask-document",
            "GET  /api/v1/profile/{user_id}",
            "PUT  /api/v1/profile/{user_id}",
            "GET  /api/v1/bookings/{user_id}",
            "GET  /api/v1/booking/{ref}",
            "GET  /api/v1/monitors",
            "GET  /api/v1/health",
        ],
        "docs": "/docs",
    }


if __name__ == "__main__":
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
