import logging
from pathlib import Path

from fastapi import APIRouter, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import settings
from app.routers import accounts, auth, goals, insights, transactions


def drop_query(record: logging.LogRecord) -> bool:
    """Keep what people search for out of the server's log."""
    if isinstance(record.args, tuple) and len(record.args) == 5:
        client, method, path, *rest = record.args
        record.args = (client, method, str(path).split("?")[0], *rest)
    return True


logging.getLogger("uvicorn.access").addFilter(drop_query)

app = FastAPI(
    title="XquitE",
    description="Your finances, finally in sync. Every dollar counted once.",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)

api = APIRouter(prefix="/api")


@api.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@api.get("/config")
def config() -> dict[str, bool]:
    return {"public_demo": settings.public_demo}


for module in (auth, accounts, transactions, insights, goals):
    api.include_router(module.router)
app.include_router(api)


# ---------- the web app ----------

WEB = Path(settings.web_dir).resolve()


@app.get("/{path:path}", include_in_schema=False)
def web_app(path: str) -> FileResponse:
    """Serve the built web app. Unknown paths get index.html, which has the router."""
    file = (WEB / path).resolve()
    if path.startswith("api/") or not (WEB / "index.html").is_file():
        raise HTTPException(404, "Not found")
    if file.is_file() and file.is_relative_to(WEB):
        return FileResponse(file)
    return FileResponse(WEB / "index.html", headers={"Cache-Control": "no-cache"})
