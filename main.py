from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
from fastapi.responses import JSONResponse
from fastapi.openapi.utils import get_openapi
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.router import api_router
from app.db.session import Base, engine, ensure_audit_columns
from app.db.session import SessionLocal
import app.db.models  # noqa: F401
from app.services.auth_service import seed_default_admin

app = FastAPI(
    title="DocPatient",
    swagger_ui_parameters={"defaultModelsExpandDepth": -1},
)


def _format_validation_errors(errors: list[dict]) -> list[dict]:
    formatted: list[dict] = []
    for err in errors:
        field = err.get("loc", [])[-1] if err.get("loc") else None
        message = err.get("msg", "Invalid value")

        # Convert technical regex mismatch to user-friendly copy for phone.
        if field == "phone" and err.get("type") == "string_pattern_mismatch":
            message = "Phone number must be 10 digits with +91 prefix (e.g. +919876543210)."

        formatted.append({**err, "msg": message})
    return formatted


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail
    if isinstance(detail, dict) and "message" in detail and "code" in detail:
        payload = {"status_code": exc.status_code, **detail}
    else:
        payload = {
            "status_code": exc.status_code,
            "code": "HTTP_ERROR",
            "message": str(detail),
        }
    return JSONResponse(status_code=exc.status_code, content={"error": payload})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
    formatted_errors = _format_validation_errors(exc.errors())
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "status_code": 422,
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": formatted_errors,
            }
        },
    )


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    ensure_audit_columns()
    db = SessionLocal()
    try:
        seed_default_admin(db)
    finally:
        db.close()


app.include_router(api_router, prefix="/api/v1")


def custom_openapi():
    openapi_schema = get_openapi(
        title=app.title,
        version="0.1.0",
        routes=app.routes,
    )

    for path_item in openapi_schema.get("paths", {}).values():
        for operation in path_item.values():
            responses = operation.get("responses", {})
            responses.pop("422", None)

    schemas = openapi_schema.get("components", {}).get("schemas", {})
    schemas.pop("HTTPValidationError", None)
    schemas.pop("ValidationError", None)

    return openapi_schema


app.openapi = custom_openapi


