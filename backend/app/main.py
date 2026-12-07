"""FastAPI application entrypoint for AquaShield Lite Backend."""

import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.database import create_db_engine, init_db
from app.routers import alerts, analytics, auth, devices, health, telemetry
from app.services.anomaly_detection import AnomalyDetectionService
from app.utils.helpers import build_response, utc_now

settings = get_settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("aquashield")


def create_app(custom_settings: Optional[Settings] = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    current_settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Initialize SQLite schema and shared services at startup."""
        if custom_settings is None:
            init_db()
        else:
            init_db(create_db_engine(current_settings.database_url))
        app.state.started_at = utc_now()
        app.state.anomaly_service = AnomalyDetectionService(current_settings)
        logger.info("AquaShield Lite backend initialized (env=%s)", current_settings.environment)
        yield
        logger.info("AquaShield Lite backend shutting down")

    application = FastAPI(
        title=current_settings.app_name,
        version=current_settings.app_version,
        description=(
            "Backend REST API for AquaShield Lite: Intelligent IoT-Based Water Leakage "
            "Detection, Flow Monitoring, and Anomaly Detection System Using ESP32."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=current_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.middleware("http")
    async def enforce_payload_limit(request: Request, call_next):
        """Reject excessively large request bodies to protect the server."""
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > current_settings.max_payload_bytes:
                    return JSONResponse(
                        status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                        content=build_response(
                            success=False,
                            message="Request payload exceeds maximum allowed size",
                            data=None,
                            errors=[
                                {
                                    "max_payload_bytes": current_settings.max_payload_bytes,
                                    "received_bytes": int(content_length),
                                }
                            ],
                        ),
                    )
            except ValueError:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content=build_response(
                        success=False,
                        message="Invalid Content-Length header",
                        data=None,
                    ),
                )
        return await call_next(request)

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        """Return consistent JSON envelope on Pydantic/request validation errors."""
        formatted_errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", [])),
                "message": err.get("msg", "Invalid value"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=build_response(
                success=False,
                message="Request validation failed",
                data=None,
                errors=formatted_errors,
            ),
        )

    @application.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        """Return consistent JSON envelope on HTTP exceptions."""
        return JSONResponse(
            status_code=exc.status_code,
            content=build_response(
                success=False,
                message=str(exc.detail),
                data=None,
                errors=[{"detail": exc.detail}],
            ),
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        """Log unexpected errors and return a safe 500 response without leaking internals."""
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=build_response(
                success=False,
                message="Internal server error",
                data=None,
            ),
        )

    application.include_router(health.router)
    application.include_router(auth.router)
    application.include_router(telemetry.router)
    application.include_router(alerts.router)
    application.include_router(analytics.router)
    application.include_router(devices.router)

    return application


app = create_app()
