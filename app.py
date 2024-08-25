from typing import Literal, Optional
import uvicorn
from fastapi import Depends
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from pydantic import BaseModel
import os
from modules.database import (
    Ingested,
    Status,
    add_ingested,
    add_status,
    Session
)

app = FastAPI()

# TODO: Add Endpoints Below.

@app.get("/")
async def root():
    return "Root API"
