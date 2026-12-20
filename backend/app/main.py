import hmac
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.analysis import router as analysis_router
from app.api.auth import router
from app.api.business import router as business_router
from app.config import Settings
from app.db.business import BUSINESS_REVISION
from app.db.schema import AUTH_REVISION
from app.db.session import engine_for, sessions_for
from app.security.credentials import new_secret, password_hash
from app.services.auth import AuthProblem, utc_now
from app.services.mail import SmtpMailer

logger = logging.getLogger(__name__)
PRIVATE_HEADERS = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def create_app(settings=None, mailer=None, clock=utc_now):
    @asynccontextmanager
    async def lifespan(app):
        config = settings or Settings()
        engine = engine_for(config.sqlalchemy_database_url, config.aspire_db_role)
        app.state.settings = config
        app.state.engine = engine
        app.state.sessions = sessions_for(engine)
        app.state.mailer = mailer or SmtpMailer(config)
        app.state.clock = clock
        try:
            app.state.dummy_hash = await password_hash(new_secret())
            yield
        finally:
            await engine.dispose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def boundary(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            supplied = request.headers.get("x-aspire-bff-key", "")
            expected = app.state.settings.aspire_bff_key.get_secret_value()
            if request.headers.get("origin") is not None or not hmac.compare_digest(
                supplied.encode(), expected.encode()
            ):
                return JSONResponse({"code": "unauthorized"}, 401, headers=PRIVATE_HEADERS)
        try:
            response = await call_next(request)
        except Exception:  # noqa: BLE001 - redact errors at the process or request boundary
            logger.error("application_request_failed method=%s", request.method)
            return JSONResponse({"code": "unavailable"}, 503, headers=PRIVATE_HEADERS)
        response.headers.update(PRIVATE_HEADERS)
        return response

    @app.exception_handler(AuthProblem)
    async def auth_problem(_request, problem):
        headers = {"Retry-After": str(problem.retry_after)} if problem.retry_after else {}
        return JSONResponse({"code": problem.code}, problem.status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def invalid(_request, _error):
        return JSONResponse({"code": "invalid"}, 400)

    @app.exception_handler(SQLAlchemyError)
    async def unavailable(_request, _error):
        logger.warning("application_database_unavailable")
        return JSONResponse({"code": "unavailable"}, 503)

    @app.get("/health/live")
    async def live():
        return {"status": "ok"}

    @app.get("/health/ready")
    async def ready():
        async with app.state.engine.connect() as connection:
            revision = await connection.scalar(text("SELECT version_num FROM alembic_version"))
        expected = (
            (BUSINESS_REVISION,)
            if app.state.settings.aspire_data_key
            else (
                AUTH_REVISION,
                "91b0001",
                "91b0002",
                BUSINESS_REVISION,
            )
        )
        if revision not in expected:
            return JSONResponse({"status": "unavailable"}, 503)
        return {"status": "ready"}

    app.include_router(router)
    app.include_router(business_router)
    app.include_router(analysis_router)
    return app


app = create_app()
