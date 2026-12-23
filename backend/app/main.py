# FastAPI app: lifespan, CORS, router includes, exception handlers, and /health (Source: ARCH.md §3.2/§3.6, cursorrules)
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.routers import ai, alerts, auth, jobs, profile, saved
from app.services.scheduler import scheduler, start_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()
    yield
    scheduler.shutdown()


app = FastAPI(title="JobRadar API", lifespan=lifespan)

# CORS — the configured frontend origin may call the API. In development we also allow
# any localhost / 127.0.0.1 port via regex, so the app keeps working when Vite falls back
# to a different port (e.g. 5174 when 5173 is already in use). Production stays locked to
# the single configured FRONTEND_URL.
cors_kwargs: dict = {
    "allow_credentials": True,
    "allow_methods": ["*"],
    "allow_headers": ["*"],
}
if settings.ENVIRONMENT == "development":
    cors_kwargs["allow_origin_regex"] = r"https?://(localhost|127\.0\.0\.1)(:\d+)?"
else:
    cors_kwargs["allow_origins"] = [settings.FRONTEND_URL]

app.add_middleware(CORSMiddleware, **cors_kwargs)


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # Emit the standard error envelope; HTTPException.detail may carry {code, message, field}.
    detail = exc.detail
    if isinstance(detail, dict):
        error = {
            "code": detail.get("code", "INTERNAL_ERROR"),
            "message": detail.get("message", "An error occurred."),
            "field": detail.get("field"),
        }
    else:
        error = {"code": "INTERNAL_ERROR", "message": str(detail), "field": None}
    return JSONResponse(status_code=exc.status_code, content={"success": False, "error": error})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    # Convert Pydantic request-validation errors into the standard VALIDATION_ERROR envelope.
    first_error = exc.errors()[0] if exc.errors() else {}
    field = first_error.get("loc", [None])[-1]
    return JSONResponse(
        status_code=422,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": first_error.get("msg", "Validation failed."),
                "field": str(field) if field else None,
            },
        },
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # Any unhandled error becomes the INTERNAL_ERROR envelope — never a stack trace or {"detail": ...}.
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": {"code": "INTERNAL_ERROR", "message": "An unexpected error occurred.", "field": None},
        },
    )


# Router placeholders — mounted under their router name (no /v1 prefix), per API-CONTRACTS.md §1.
app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(jobs.router, prefix="/jobs", tags=["jobs"])
app.include_router(profile.router, prefix="/profile", tags=["profile"])
app.include_router(saved.router, prefix="/saved", tags=["saved"])
app.include_router(alerts.router, prefix="/alerts", tags=["alerts"])
app.include_router(alerts.ws_router, tags=["alerts"])  # WebSocket at absolute /ws/alerts/{user_id}
app.include_router(ai.router, prefix="/ai", tags=["ai"])


@app.get("/health")
async def health():
    return {
        "success": True,
        "data": {"status": "ok", "environment": settings.ENVIRONMENT},
        "message": "Service healthy",
    }
