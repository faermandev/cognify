from __future__ import annotations

import asyncio
import json
import os
from enum import Enum
from typing import AsyncGenerator

import chromadb
from dotenv import load_dotenv
from langchain_chroma import Chroma
from langchain_community.document_loaders import PyPDFLoader
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 150
TOP_K = 4
COLLECTION_NAME = "clt_docs"

SYSTEM_PROMPT = (
    "You are an assistant specialized in answering questions about documents. "
    "CRITICAL RULE: You MUST always respond in the exact same language the user wrote their question in. "
    "If the question is in English, respond in English. If in Portuguese, respond in Portuguese. "
    "This rule overrides everything else, including the language of the document context. "
    "Use the context below to answer. Give a complete and helpful answer based on what is available. "
    "Only say you could not find the information if the context is completely unrelated to the question."
)


class IngestStatus(str, Enum):
    PROCESSING = "processing"
    READY      = "ready"
    ERROR      = "error"


_vectorstore: Chroma | None = None
_llm: ChatOpenAI | None = None


def get_vectorstore() -> Chroma:
    global _vectorstore
    if _vectorstore is None:
        embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
        client = chromadb.HttpClient(
            host=os.getenv("CHROMA_HOST", "localhost"),
            port=int(os.getenv("CHROMA_PORT", "8000")),
        )
        _vectorstore = Chroma(
            client=client,
            collection_name=COLLECTION_NAME,
            embedding_function=embeddings,
        )
    return _vectorstore


def get_llm() -> ChatOpenAI:
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(model="gpt-4o-mini", temperature=0, streaming=True)
    return _llm


_status: dict[str, IngestStatus] = {}
_documents: list[str] = []


def get_status(filename: str) -> IngestStatus:
    return _status.get(filename, IngestStatus.ERROR)


def get_documents() -> list[str]:
    return list(_documents)


def _ingest_sync(filename: str, tmp_path: str) -> None:
    try:
        loader = PyPDFLoader(tmp_path)
        pages = loader.load()
        for page in pages:
            page.metadata["source"] = filename

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
        )
        chunks = splitter.split_documents(pages)

        vs = get_vectorstore()
        vs.add_documents(chunks)

        if filename not in _documents:
            _documents.append(filename)
        _status[filename] = IngestStatus.READY
        print(f"[ingest] Done: {filename} ({len(chunks)} chunks)")
    except Exception as exc:
        print(f"[ingest] Error indexing {filename}: {exc}")
        _status[filename] = IngestStatus.ERROR
    finally:
        os.unlink(tmp_path)


async def ingest_async(filename: str, tmp_path: str) -> None:
    _status[filename] = IngestStatus.PROCESSING
    await asyncio.to_thread(_ingest_sync, filename, tmp_path)


async def generate_suggestions(filename: str) -> list[str]:
    vs = get_vectorstore()
    llm = get_llm()

    docs = vs.similarity_search("main topics content overview summary", k=6,
                                filter={"source": filename})
    if not docs:
        return []

    context = "\n\n".join(d.page_content for d in docs)
    messages = [
        SystemMessage(content=(
            "Based on the document excerpt below, generate exactly 4 specific questions "
            "a user might ask about this document. "
            "Return only the questions, one per line, without numbering or bullet points. "
            "Write the questions in the same language as the document."
        )),
        HumanMessage(content=f"Document:\n{context}"),
    ]
    response = await llm.ainvoke(messages)
    lines = [l.strip() for l in response.content.strip().split("\n") if l.strip()]
    return lines[:4]


def _detect_language(text: str) -> str:
    portuguese_markers = {"ção", "ões", "ã", "à", "é", "ê", "ó", "ô", "ú", "ü"}
    has_pt = any(m in text.lower() for m in portuguese_markers)
    latin_chars = sum(1 for c in text if c.isalpha())
    non_ascii = sum(1 for c in text if ord(c) > 127)
    if has_pt or (latin_chars > 0 and non_ascii / max(latin_chars, 1) > 0.1):
        return "Portuguese"
    return "English"


async def stream_answer(question: str, document: str | None = None) -> AsyncGenerator[str, None]:
    vs = get_vectorstore()
    llm = get_llm()

    kwargs = {"filter": {"source": document}} if document else {}
    docs = vs.similarity_search(question, k=TOP_K, **kwargs)

    sources = [
        {
            "content": doc.page_content,
            "source": doc.metadata.get("source", "document"),
            "score": 1.0,
        }
        for doc in docs
    ]
    yield f"event: sources\ndata: {json.dumps(sources, ensure_ascii=False)}\n\n"

    language = _detect_language(question)
    context = "\n\n---\n\n".join(doc.page_content for doc in docs)
    messages = [
        SystemMessage(content=SYSTEM_PROMPT + f"\n\nThe user's question is written in {language}. You MUST respond in {language}."),
        HumanMessage(content=f"Context:\n{context}\n\nQuestion: {question}"),
    ]

    async for chunk in llm.astream(messages):
        if chunk.content:
            for line in str(chunk.content).split("\n"):
                yield f"data: {line}\n"
            yield "\n"

    yield "event: done\ndata: \n\n"
