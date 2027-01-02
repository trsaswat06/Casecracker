import logging

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .routers import attempts, auth, cases, progress
from .services.datalab import DataLabError

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="CaseCracker API", version="1.0.0", docs_url="/api/docs", openapi_url="/api/openapi.json",
              description="Gamified business case learning. All cases and figures are fictional.")
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origin_list, allow_credentials=True,
                   allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Authorization", "Content-Type"])


@app.exception_handler(DataLabError)
def data_lab_error(_: Request, error: DataLabError):
    return JSONResponse({"detail": str(error)}, status_code=422)


@app.get("/api/health", tags=["Health"])
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok"}


for module in (auth, cases, attempts, progress):
    app.include_router(module.router, prefix="/api")
