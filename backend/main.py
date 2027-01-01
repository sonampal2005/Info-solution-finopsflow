"""
FinOpsFlow: FastAPI Application Entry Point.

Run locally from project root:
    uvicorn backend.main:app --reload --port 8000
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.config import ALLOWED_CORS_ORIGINS
from backend.db.duckdb_service import AnalyticsDatabaseError
from backend.routers.analytics import router as analytics_router
from backend.routers.anomalies import router as anomalies_router


app = FastAPI(
    title="FinOpsFlow Analytics API",
    description=(
        "Cloud Cost Intelligence, Unit Economics, and ML Spend Anomaly REST API "
        "backed by DuckDB, FOCUS 1.0 dbt marts, and Isolation Forest."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(AnalyticsDatabaseError)
async def handle_database_error(_request: Request, exc: AnalyticsDatabaseError) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "error": "analytics_database_unavailable",
            "message": str(exc),
        },
    )


@app.get("/", tags=["Health"], summary="API Root")
def root() -> dict[str, str]:
    return {
        "service": "FinOpsFlow Analytics API",
        "docs": "/docs",
        "health": "/api/health",
    }


app.include_router(analytics_router)
app.include_router(anomalies_router)
