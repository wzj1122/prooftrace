import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import SessionLocal
from .errors import register_error_handlers
from .logging_config import configure_logging
from .middleware import RateLimitMiddleware, RequestContextMiddleware
from .routers import activity, auth, claims, demo, evidence, health, matrices, papers, projects, reports, reviews, tasks, ws
from .services.demo.bootstrap import bootstrap_demo
from .services.demo.scheduler import DemoScheduler
from .services.job_worker import JobWorker
from .services.jobs import recover_expired_jobs


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        session_factory = app.state.session_factory
        if settings.demo_mode:
            with session_factory() as db:
                bootstrap_demo(db)
        with session_factory() as db:
            recover_expired_jobs(db)
        worker = JobWorker(session_factory)
        scheduler = DemoScheduler(session_factory)
        worker_task = asyncio.create_task(worker.run_forever()) if settings.job_worker_enabled else None
        scheduler_task = asyncio.create_task(scheduler.run_forever()) if settings.demo_mode else None
        app.state.worker = worker
        app.state.demo_scheduler = scheduler
        try:
            yield
        finally:
            worker.stop()
            scheduler.stop()
            for task in (worker_task, scheduler_task):
                if task is not None:
                    task.cancel()
                    with suppress(asyncio.CancelledError):
                        await task

    app = FastAPI(title="ProofTrace API", version="1.0.0", lifespan=lifespan)
    app.state.session_factory = SessionLocal
    register_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "Content-Range", "Accept-Ranges"],
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.include_router(health.router)
    app.include_router(auth.router, prefix="/v1")
    app.include_router(demo.router, prefix="/v1")
    app.include_router(projects.router, prefix="/v1")
    app.include_router(activity.router, prefix="/v1")
    app.include_router(papers.router, prefix="/v1")
    app.include_router(matrices.router, prefix="/v1")
    app.include_router(claims.router, prefix="/v1")
    app.include_router(evidence.router, prefix="/v1")
    app.include_router(reviews.router, prefix="/v1")
    app.include_router(tasks.router, prefix="/v1")
    app.include_router(reports.router, prefix="/v1")
    app.include_router(ws.router, prefix="/v1")
    return app


app = create_app()
