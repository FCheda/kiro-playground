# Design Document: AI Chatbot File Explorer

## Overview

This document describes the technical design for a full-stack web application combining a chatbot UI (backed by a LangGraph agent using Google Gemini) and a file explorer UI (for uploading, listing, and managing files). The system is designed to work out of the box with zero configuration by automatically falling back to local service implementations when remote credentials are absent.

The backend is a Python FastAPI application. The frontend is a single-page application (React). Four databases (SQL, vector, graph, MongoDB) and one file store are each independently switchable between local and remote via environment variables.

---

## Architecture

```mermaid
graph TB
    subgraph Frontend
        ChatUI[Chatbot UI]
        FileUI[File Explorer UI]
    end

    subgraph Backend["Backend (FastAPI)"]
        ChatRouter[/chat router/]
        FileRouter[/files router/]
        Agent[LangGraph Agent]
        Processor[File Processor]
        ConfigLayer[Config / Service Factory]
    end

    subgraph Storage
        FileStore["File Store\n(local folder | S3 | GCS)"]
        SQLDB["SQL DB\n(SQLite | remote SQL)"]
        VectorDB["Vector DB\n(ChromaDB | remote)"]
        GraphDB["Graph DB\n(TinkerGraph | remote Gremlin)"]
        MongoDB["MongoDB\n(mongomock | remote)"]
    end

    ChatUI -->|WebSocket / HTTP| ChatRouter
    FileUI -->|HTTP REST| FileRouter
    ChatRouter --> Agent
    Agent -->|Gemini API| GeminiAPI[Google Gemini]
    FileRouter --> Processor
    FileRouter --> FileStore
    FileRouter --> SQLDB
    Processor --> SQLDB
    Processor --> VectorDB
    Processor --> GraphDB
    Processor --> MongoDB
    ConfigLayer --> FileStore
    ConfigLayer --> SQLDB
    ConfigLayer --> VectorDB
    ConfigLayer --> GraphDB
    ConfigLayer --> MongoDB
```

### Key Design Decisions

- **FastAPI** is chosen for its async support, automatic OpenAPI docs, and Pydantic integration.
- **LangGraph** manages agent state and conversation history as a graph of nodes, making it straightforward to add tools later.
- **Service Factory pattern**: at startup, `ConfigLayer` reads environment variables and instantiates the correct backend for each service. All application code depends on abstract interfaces, not concrete implementations.
- **Fallback-first**: if a remote credential is absent, the local implementation is used automatically and a warning is logged. No exception is raised.
- **Migrations via Alembic**: SQL schema changes are applied automatically at startup.

---

## Components and Interfaces

### Backend Components

#### `config.py` — Service Factory

Reads `.env` at startup (via `python-dotenv`) and exposes a `Settings` object plus factory functions:

```python
def get_file_store() -> FileStoreProtocol: ...
def get_sql_engine() -> AsyncEngine: ...
def get_vector_client() -> VectorClientProtocol: ...
def get_graph_client() -> GraphClientProtocol: ...
def get_mongo_client() -> MongoClientProtocol: ...
```

Each factory checks the relevant env var and returns the appropriate implementation.

#### `routers/chat.py` — Chat Router

- `POST /chat/message` — accepts `{ session_id, message }`, invokes the LangGraph agent, returns `{ response }`.
- `GET /chat/history/{session_id}` — returns conversation history for a session.

#### `routers/files.py` — File Router

- `GET /files` — lists all files from File_Store + File_Index.
- `POST /files/upload` — accepts multipart form data, writes to File_Store, upserts File_Index row.
- `DELETE /files/{filename}` — removes from File_Store and File_Index.
- `POST /files/{filename}/process` — triggers Processor for the given file.

#### `agent/graph.py` — LangGraph Agent

Defines a LangGraph `StateGraph` with:
- `input_node`: receives user message, appends to conversation history.
- `llm_node`: calls Google Gemini via `langchain-google-genai`, returns response.
- `output_node`: formats and returns the response.

Conversation history is stored in-memory per `session_id` (a dict keyed by session ID). For production, this can be swapped for a persistent store.

#### `processor/pipeline.py` — File Processor

Placeholder pipeline that:
1. Reads the file from File_Store.
2. Updates File_Index `processed` status to `processing`.
3. Runs extraction steps (stubbed for now).
4. Sets status to `true` on success or `error` on failure.

#### `db/models.py` — SQLAlchemy Models

Defines the `FileIndex` ORM model (see Data Models).

#### `storage/` — File Store Implementations

- `LocalFileStore`: reads/writes from `./data/files` (or `LOCAL_FILE_PATH`).
- `S3FileStore`: wraps `boto3`.
- `GCSFileStore`: wraps `google-cloud-storage`.

All implement `FileStoreProtocol`:

```python
class FileStoreProtocol(Protocol):
    async def write(self, filename: str, data: bytes) -> None: ...
    async def read(self, filename: str) -> bytes: ...
    async def delete(self, filename: str) -> None: ...
    async def list(self) -> list[FileInfo]: ...
    async def exists(self, filename: str) -> bool: ...
```

### Frontend Components

#### `ChatPanel`

- Message input (textarea + send button).
- Scrollable conversation history.
- Loading spinner while awaiting response.
- Error banner on failure.
- Maintains `session_id` in component state (UUID generated on mount).

#### `FileExplorerPanel`

- File list table: name, size, upload date, processed status badge.
- Upload button (hidden `<input type="file" multiple>`).
- Per-row Delete and Process buttons.
- Processing spinner per row while processing.
- Error display per row or global banner.

#### `App`

Top-level layout splitting the viewport into `ChatPanel` (left) and `FileExplorerPanel` (right), or stacked on mobile.

---

## Data Models

### SQL: `file_index` table

| Column | Type | Notes |
|---|---|---|
| `id` | INTEGER PK | Auto-increment |
| `filename` | VARCHAR(512) | Unique, not null |
| `file_size` | BIGINT | Bytes |
| `upload_timestamp` | DATETIME | UTC, default now |
| `processed` | VARCHAR(16) | `false` / `true` / `error` / `processing` |
| `metadata` | JSON | Arbitrary key-value pairs |

SQLAlchemy model:

```python
class FileIndex(Base):
    __tablename__ = "file_index"
    id: Mapped[int] = mapped_column(primary_key=True)
    filename: Mapped[str] = mapped_column(String(512), unique=True, nullable=False)
    file_size: Mapped[int] = mapped_column(BigInteger)
    upload_timestamp: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processed: Mapped[str] = mapped_column(String(16), default="false")
    metadata_json: Mapped[dict] = mapped_column(JSON, default=dict)
```

### Pydantic API Schemas

```python
class MessageRequest(BaseModel):
    session_id: str
    message: str

class MessageResponse(BaseModel):
    session_id: str
    response: str

class FileInfo(BaseModel):
    filename: str
    file_size: int
    upload_timestamp: datetime
    processed: str  # "false" | "true" | "error" | "processing"
    metadata: dict = {}

class UploadResponse(BaseModel):
    filename: str
    status: str  # "created" | "updated"

class ProcessResponse(BaseModel):
    filename: str
    processed: str
```

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GEMINI_API_KEY` | — | Required. Google Gemini API key. |
| `FILE_STORE` | `local` | `local`, `s3`, or `gcs` |
| `LOCAL_FILE_PATH` | `./data/files` | Path for local file storage |
| `S3_BUCKET_NAME` | — | S3 bucket name |
| `AWS_ACCESS_KEY_ID` | — | AWS credentials |
| `AWS_SECRET_ACCESS_KEY` | — | AWS credentials |
| `GCS_BUCKET_NAME` | — | GCS bucket name |
| `GOOGLE_APPLICATION_CREDENTIALS` | — | Path to GCS service account JSON |
| `SQL_DATABASE_URL` | — | SQLAlchemy URL; falls back to SQLite |
| `LOCAL_SQLITE_PATH` | `./data/db.sqlite3` | SQLite file path |
| `VECTOR_DB_URL` | — | Remote ChromaDB URL; falls back to local |
| `LOCAL_VECTOR_PATH` | `./data/chroma` | ChromaDB persistent directory |
| `GRAPH_DB_URL` | — | Gremlin WebSocket URL; falls back to TinkerGraph |
| `MONGODB_URL` | — | MongoDB connection string; falls back to mongomock |

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*


### Property 1: Message round trip

*For any* valid user message sent to the agent within a session, the system should return a non-empty response that is appended to the conversation history.

**Validates: Requirements 1.2, 1.3**

### Property 2: Conversation history is session-scoped

*For any* sequence of messages sent within the same session ID, each subsequent agent invocation should have access to all prior messages in that session.

**Validates: Requirements 1.6**

### Property 3: File upload round trip

*For any* file uploaded via the API, after a successful upload: (a) the file must be retrievable from the File_Store, (b) the File_Index must contain an entry for that filename with `processed = false`, and (c) all required fields (filename, file_size, upload_timestamp, processed, metadata) must be present and non-null.

**Validates: Requirements 4.2, 6.5**

### Property 4: Upload overwrite is idempotent on the index

*For any* filename, uploading a file with that name twice should result in exactly one entry in the File_Index (not two), with the latest file content in the File_Store.

**Validates: Requirements 4.3**

### Property 5: Delete removes from both store and index

*For any* file that exists in the system, after a successful delete request: the file must not be retrievable from the File_Store and no entry for that filename must exist in the File_Index.

**Validates: Requirements 5.1**

### Property 6: Processing status transitions are correct

*For any* file in the File_Index, after invoking the Processor: if processing succeeds the status must be `true`; if processing raises an error the status must be `error`. The status must never remain `processing` after the pipeline completes or fails.

**Validates: Requirements 6.2, 6.4**

### Property 7: File list includes processed status from SQL_DB

*For any* set of files in the File_Store, the `GET /files` response must include the `processed` status for each file as stored in the File_Index, not a default value.

**Validates: Requirements 3.1, 3.2**

### Property 8: File store fallback when credentials absent

*For any* startup configuration where `FILE_STORE` is unset or required cloud credentials are missing, the active File_Store must be the local folder implementation (not S3 or GCS), and a warning must be logged.

**Validates: Requirements 7.4, 12.5**

### Property 9: SQL DB fallback when URL absent

*For any* startup configuration where `SQL_DATABASE_URL` is not set, the active SQL_DB must be a SQLite instance at the configured path, and a warning must be logged.

**Validates: Requirements 8.2, 12.1**

### Property 10: Vector DB fallback when URL absent

*For any* startup configuration where `VECTOR_DB_URL` is not set, the active Vector_DB must be a ChromaDB persistent instance at the configured path, and a warning must be logged.

**Validates: Requirements 9.2, 12.2**

### Property 11: Graph DB fallback when URL absent

*For any* startup configuration where `GRAPH_DB_URL` is not set, the active Graph_DB must be an in-process TinkerGraph instance with a verified Gremlin traversal source, and a warning must be logged.

**Validates: Requirements 10.3, 12.3**

### Property 12: MongoDB fallback when URL absent

*For any* startup configuration where `MONGODB_URL` is not set, the active Mongo_DB must be a mongomock instance, and a warning must be logged.

**Validates: Requirements 11.2, 12.4**

---

## Error Handling

### API Error Responses

All FastAPI endpoints return structured error responses:

```python
class ErrorResponse(BaseModel):
    detail: str
    code: str  # e.g. "FILE_NOT_FOUND", "UPLOAD_FAILED", "AGENT_ERROR"
```

HTTP status codes:
- `400` — bad request (e.g. empty filename)
- `404` — file not found
- `409` — conflict (reserved for future use)
- `500` — internal server error (storage failure, agent failure)
- `503` — service unavailable (DB not ready)

### Startup Errors

- Missing `GEMINI_API_KEY`: raises `ValueError` immediately, process exits with non-zero code.
- Any local service that fails to initialize (e.g. cannot create directory): raises `RuntimeError`, process exits.
- Remote service connection failure at startup: logs a warning and falls back to local; does not exit.

### Agent Errors

- Gemini API errors (rate limit, network): caught in `llm_node`, returns a user-facing error message via the `ErrorResponse` schema.
- LangGraph internal errors: caught at the router level, returns `500`.

### File Store Errors

- File not found: `FileNotFoundError` mapped to `404`.
- Storage write failure: mapped to `500` with descriptive message.
- Cloud credential errors: caught at startup, triggers fallback to local.

### Processor Errors

- Any exception during pipeline execution: caught, status set to `error` in File_Index, error detail stored in `metadata_json["error"]`.

---

## Testing Strategy

### Dual Testing Approach

Both unit tests and property-based tests are required. They are complementary:
- Unit tests cover specific examples, integration points, and error conditions.
- Property-based tests verify universal correctness across randomized inputs.

### Unit Tests

Focus areas:
- Config factory: verify correct implementation is returned for each env var combination.
- File router: upload, list, delete, process endpoints with mocked store and DB.
- Agent router: message endpoint with mocked LangGraph/Gemini.
- Processor: success and failure paths, status transitions.
- Startup: verify all five services initialize in local mode with no env vars set (smoke test).
- Error propagation: verify each error condition returns the correct HTTP status and `ErrorResponse`.

### Property-Based Tests

Library: **Hypothesis** (Python).

Each property test runs a minimum of 100 iterations (`@settings(max_examples=100)`).

Each test is tagged with a comment referencing the design property:
```python
# Feature: ai-chatbot-file-explorer, Property N: <property_text>
```

Property test mapping:

| Design Property | Test Description |
|---|---|
| Property 1 | For random messages, agent returns non-empty response appended to history |
| Property 2 | For random message sequences in a session, prior messages are in context |
| Property 3 | For random filenames/content, upload → retrieve → check index fields |
| Property 4 | For random filenames, double-upload → exactly one File_Index entry |
| Property 5 | For random existing files, delete → not in store, not in index |
| Property 6 | For random files, process success → status=true; process failure → status=error |
| Property 7 | For random file sets, GET /files response matches File_Index processed values |
| Property 8 | For any missing cloud config, active store is local + warning logged |
| Property 9 | For absent SQL_DATABASE_URL, active DB is SQLite + warning logged |
| Property 10 | For absent VECTOR_DB_URL, active DB is ChromaDB local + warning logged |
| Property 11 | For absent GRAPH_DB_URL, active DB is TinkerGraph + warning logged |
| Property 12 | For absent MONGODB_URL, active DB is mongomock + warning logged |

### Test Infrastructure

- Use `pytest` as the test runner.
- Use `pytest-asyncio` for async FastAPI tests.
- Use `httpx.AsyncClient` with `ASGITransport` for endpoint tests (no real server needed).
- Mock external services (Gemini, S3, GCS) with `unittest.mock` / `pytest-mock`.
- Use `hypothesis` strategies: `st.text()`, `st.binary()`, `st.lists()`, `st.fixed_dictionaries()`.
- SQLite in-memory (`:memory:`) for all SQL tests.
- ChromaDB ephemeral client for vector tests.
- mongomock for all MongoDB tests.
