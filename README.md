# Cognify

AI-powered document Q&A using Retrieval-Augmented Generation (RAG).

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 14 (App Router) + Tailwind CSS |
| Backend | Python 3.11 + FastAPI + LangChain |
| Vector Store | ChromaDB |
| LLM / Embeddings | OpenAI (gpt-4o-mini / text-embedding-3-small) |

## Features

- Upload PDF documents and ask questions about their content
- Streaming AI responses with Markdown rendering
- Auto-generated suggested questions based on document content
- Multiple independent chats, each with its own document
- Source viewer showing which document excerpts were used

## Requirements

- Python 3.11+
- Node.js 20+
- Docker + Docker Compose
- OpenAI API key

## Local Development

### 1. Clone the repository

```bash
git clone <repo-url>
cd rag-system
```

### 2. Start ChromaDB

```bash
docker compose up -d
```

### 3. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # Add your OPENAI_API_KEY
uvicorn main:app --reload --port 8080
```

### 4. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

## Production Deployment

### Environment variables

| Variable | Description |
|----------|-------------|
| `OPENAI_API_KEY` | OpenAI API key (required) |
| `CHROMA_HOST` | ChromaDB host (default: `localhost`) |
| `CHROMA_PORT` | ChromaDB port (default: `8000`) |

### Backend (Railway / Render / Fly.io)

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8080
```

Set `OPENAI_API_KEY` as an environment variable in your platform dashboard.
Update the CORS origin in `main.py` to match your frontend URL.

### Frontend (Vercel)

```bash
cd frontend
npm run build
```

Set the backend URL in [frontend/src/app/api/ask/route.ts](frontend/src/app/api/ask/route.ts) and [frontend/src/app/api/upload/route.ts](frontend/src/app/api/upload/route.ts):

```ts
const BACKEND = "https://your-backend-url.com";
```

Then deploy via the Vercel CLI or connect the GitHub repository in the Vercel dashboard.

### ChromaDB (production)

Use a managed vector database or deploy ChromaDB with persistent storage:

```yaml
# docker-compose.yml (production)
services:
  chromadb:
    image: chromadb/chroma:0.5.23
    ports:
      - "8000:8000"
    volumes:
      - chroma-data:/chroma/chroma
    environment:
      - CHROMA_SERVER_AUTHN_CREDENTIALS=your-token
      - CHROMA_SERVER_AUTHN_PROVIDER=chromadb.auth.token_authn.TokenAuthenticationServerProvider
volumes:
  chroma-data:
```

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/upload` | Upload a PDF (returns immediately, indexes in background) |
| `GET` | `/api/documents/{name}/status` | Check indexing status (`processing`, `ready`, `error`) |
| `GET` | `/api/documents` | List all indexed documents |
| `GET` | `/api/suggestions?name=file.pdf` | Get suggested questions for a document |
| `POST` | `/api/ask` | Ask a question (SSE streaming response) |

### POST /api/ask

```json
{
  "question": "What are the main topics?",
  "document": "filename.pdf"
}
```

Response: `text/event-stream`

```
event: sources
data: [{"content": "...", "source": "file.pdf", "score": 1.0}]

data: The document covers...
data:  three main topics:

event: done
data:
```

## Project Structure

```
cognify/
├── docker-compose.yml
├── backend/
│   ├── main.py           # FastAPI app, CORS, endpoints
│   ├── rag_service.py    # RAG pipeline + SSE streaming
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    └── src/
        ├── app/
        │   ├── api/ask/route.ts
        │   ├── api/upload/route.ts
        │   ├── api/suggestions/route.ts
        │   └── page.tsx
        └── components/
            ├── Sidebar.tsx
            ├── ChatArea.tsx
            ├── ChatInput.tsx
            ├── RightPanel.tsx
            ├── MessageBubble.tsx
            └── SourceAccordion.tsx
```
