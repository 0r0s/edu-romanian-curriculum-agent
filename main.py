from typing import Any

import uvicorn
import multiprocessing as mp

from app.config import get_settings
from app.rag import qdrant
from app.services.mcp import mcp
from app.db import init_db

settings = get_settings()
quadrant_client = qdrant.get_qdrant()


def run_api():
    uvicorn.run(
        "app.routers.api:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True,
    )


def run_mcp() -> Any:
    return mcp.run("http", False, port=settings.MCP_PORT)


if __name__ == "__main__":
    init_db()
    qdrant.ensure_collection(quadrant_client)
    api = mp.Process(target=run_api, name="api")
    mcp_proc = mp.Process(target=run_mcp, name="mcp")
    api.start()
    mcp_proc.start()
    api.join()
    mcp_proc.join()
