from __future__ import annotations

import asyncio
import os
import tempfile
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from rag_service import generate_suggestions, get_documents, get_status, ingest_async, stream_answer

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="Cognify RAG API", lifespan=lifespan)

origins = os.getenv("FRONTEND_URL", "http://localhost:3000").split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    question: str
    document: str | None = None


@app.post("/api/upload", status_code=202)
async def upload(file: UploadFile = File(...)):
    if not file.filename or not file.filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    contents = await file.read()
    filename = file.filename

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(contents)
        tmp_path = tmp.name

    asyncio.create_task(ingest_async(filename, tmp_path))

    return {"message": "Indexing started.", "name": filename}


@app.get("/api/documents/{name}/status")
async def document_status(name: str):
    status = get_status(name)
    return {"status": status.value}


@app.get("/api/documents")
async def documents():
    return get_documents()


@app.get("/api/suggestions")
async def suggestions(name: str):
    questions = await generate_suggestions(name)
    return {"suggestions": questions}


@app.post("/api/ask")
async def ask(request: AskRequest):
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Empty question.")

    return StreamingResponse(
        stream_answer(request.question, request.document),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
