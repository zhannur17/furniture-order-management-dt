from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError, TimeoutError as PoolTimeout
from starlette.exceptions import HTTPException as StarletteHTTPException

from .estimation import MaterialShortage
from .ml_duration import ModelUnavailable


class ErrorInfo(BaseModel):
    code: str
    message: str
    details: list[dict] = Field(default_factory=list)


class ErrorEnvelope(BaseModel):
    error: ErrorInfo


class OrderError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code


def error_response(status: int, code: str, message: str, details=(), headers=None):
    body = ErrorEnvelope(error=ErrorInfo(code=code, message=message, details=details))
    return JSONResponse(body.model_dump(mode="json"), status_code=status, headers=headers)


def field_path(location) -> str:
    parts = list(location)
    if parts and parts[0] in {"body", "query", "path"}:
        parts = parts[1:]
    if parts and parts[0] in {"confirmation", "draft"}:
        # The discriminated union adds the selected model tag to the field path.
        parts = parts[1:]
    field = ""
    for part in parts:
        if isinstance(part, int):
            field += f"[{part}]"
        else:
            field += ("." if field else "") + str(part)
    return (field or "body").encode("utf-8", "replace").decode()


def install_handlers(app: FastAPI) -> None:
    @app.exception_handler(ModelUnavailable)
    async def model_unavailable(request: Request, exc: ModelUnavailable):
        return error_response(503, 'model_unavailable', str(exc))

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        errors = exc.errors()
        if any(error["type"] == "json_invalid" for error in errors):
            return error_response(400, "bad_request", "The request body must be valid JSON.")
        details = [
            {"field": field_path(error["loc"]), "problem": error["msg"]}
            for error in errors
        ]
        return error_response(
            422, "invalid_order", "Check the highlighted request fields.", details
        )

    @app.exception_handler(OrderError)
    async def order_error(request: Request, exc: OrderError):
        return error_response(exc.status, exc.code, str(exc))

    @app.exception_handler(MaterialShortage)
    async def material_shortage(request: Request, exc: MaterialShortage):
        return error_response(
            409, "material_shortage", "Not enough material is available.", exc.details
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        code = {400: "bad_request", 404: "not_found", 405: "method_not_allowed"}.get(
            exc.status_code, "http_error"
        )
        return error_response(exc.status_code, code, str(exc.detail), headers=exc.headers)

    @app.exception_handler(OperationalError)
    @app.exception_handler(PoolTimeout)
    async def unavailable(request: Request, exc: Exception):
        return error_response(503, "database_unavailable", "PostgreSQL is unavailable.")
