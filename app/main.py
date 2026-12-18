import os

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import settings

app = FastAPI(title="Website2Video")

os.makedirs(settings.output_dir, exist_ok=True)

app.include_router(router, prefix="/api")
app.mount("/files", StaticFiles(directory=settings.output_dir), name="files")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.get("/")
async def root():
    return FileResponse("app/static/index.html")
