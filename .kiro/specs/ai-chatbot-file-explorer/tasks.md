# Implementation Plan: AI Chatbot File Explorer

## Overview

Incremental implementation of a full-stack web application with a LangGraph/Gemini chatbot and a file explorer backed by four switchable databases and a switchable file store. Each task builds on the previous, ending with all components wired together.

## Tasks

- [x] 1. Project scaffolding
  - Create backend directory structure: `backend/`, `backend/routers/`, `backend/agent/`, `backend/processor/`, `backend/db/`, `backend/storage/`
  - Create frontend directory structure: `frontend/src/components/`
  - Create `backend/requirements.txt` with all dependencies: fastapi, uvicorn, python-dotenv, sqlalchemy[asyncio], aiosqlite, alembic, chromadb, gremlinpython, mongomock, boto3, google-cloud-storage, langchain-google-genai, langgraph, hypothesis, pytest, pytest-asyncio, httpx
  - Create `frontend/package.json` with React, Vite, and axios dependencies
  - Create `.env.example` with all environment variables documented
  - _Requirements: 2.1, 7.1, 8.1, 9.1, 10.1, 11.1_

- [x] 2. Config and service factory
  - [x] 2.1 Implement `backend/config.py` with `Settings` (pydantic-settings) and all five factory functions: `get_file_store()`, `get_sql_engine()`, `get_vector_client()`, `get_graph_client()`, `get_mongo_client()`
    - Each factory reads the relevant env var and returns the appropriate implementation or falls back to local with a `logging.warning`
    - `get_sql_engine()` returns an `AsyncEngine` (aiosqlite for SQLite, generic async URL for remote)
    - Raise `ValueError` on startup if `GEMINI_API_KEY` is absent or empty
    - _Requirements: 2.2, 7.1–7.4, 8.1–8.2, 9.1–9.2, 10.1–10.3, 11.1–11.2, 12.6_

  - [ ]* 2.2 Write property test for file store fallback (Property 8)
    - **Property 8: File store fallback when credentials absent**
    - **Validates: Requirements 7.4, 12.5**

  - [ ]* 2.3 Write property test for SQL DB fallback (Property 9)
    - **Property 9: SQL DB fallback when URL absent**
    - **Validates: Requirements 8.2, 12.1**

  - [ ]* 2.4 Write property test for Vector DB fallback (Property 10)
    - **Property 10: Vector DB fallback when URL absent**
    - **Validates: Requirements 9.2, 12.2**

  - [ ]* 2.5 Write property test for Graph DB fallback (Property 11)
    - **Property 11: Graph DB fallback when URL absent**
    - **Validates: Requirements 10.3, 12.3**

  - [ ]* 2.6 Write property test for MongoDB fallback (Property 12)
    - **Property 12: MongoDB fallback when URL absent**
    - **Validates: Requirements 11.2, 12.4**

- [x] 3. Local service provisioning and startup
  - [x] 3.1 Implement `backend/main.py` FastAPI app with a `lifespan` startup handler that calls all five factory functions, creates local directories/files as needed, runs Alembic migrations, and logs the active backend for each service
    - Startup must complete before any requests are accepted
    - _Requirements: 12.1–12.7_

  - [ ]* 3.2 Write unit test for startup smoke test (all five services in local mode with no env vars set)
    - Verify all five services initialize without error
    - _Requirements: 12.7_

- [x] 4. SQL DB models and Alembic migrations
  - [x] 4.1 Implement `backend/db/models.py` with the `FileIndex` SQLAlchemy ORM model: `id`, `filename`, `file_size`, `upload_timestamp`, `processed`, `metadata_json`
    - _Requirements: 6.5_

  - [x] 4.2 Create Alembic configuration (`backend/alembic.ini`, `backend/alembic/env.py`) and generate the initial migration for the `file_index` table
    - _Requirements: 8.3_

  - [ ]* 4.3 Write unit tests for `FileIndex` model
    - Test field defaults, unique constraint on `filename`, and JSON metadata field
    - _Requirements: 6.5_

- [x] 5. File store implementations
  - [x] 5.1 Define `FileStoreProtocol` in `backend/storage/base.py` with `write`, `read`, `delete`, `list`, `exists` async methods and the `FileInfo` dataclass
    - _Requirements: 7.1_

  - [x] 5.2 Implement `LocalFileStore` in `backend/storage/local.py`
    - Creates `LOCAL_FILE_PATH` directory on init if absent
    - _Requirements: 7.4, 12.5_

  - [x] 5.3 Implement `S3FileStore` in `backend/storage/s3.py` wrapping `boto3`
    - _Requirements: 7.2_

  - [x] 5.4 Implement `GCSFileStore` in `backend/storage/gcs.py` wrapping `google-cloud-storage`
    - _Requirements: 7.3_

  - [ ]* 5.5 Write property test for file upload round trip (Property 3)
    - **Property 3: File upload round trip**
    - **Validates: Requirements 4.2, 6.5**

  - [ ]* 5.6 Write property test for upload overwrite idempotency (Property 4)
    - **Property 4: Upload overwrite is idempotent on the index**
    - **Validates: Requirements 4.3**

  - [ ]* 5.7 Write property test for delete removes from both store and index (Property 5)
    - **Property 5: Delete removes from both store and index**
    - **Validates: Requirements 5.1**

- [x] 6. File router endpoints
  - [x] 6.1 Implement `backend/routers/files.py` with all four endpoints: `GET /files`, `POST /files/upload`, `DELETE /files/{filename}`, `POST /files/{filename}/process`
    - `GET /files`: merges File_Store listing with File_Index processed status
    - `POST /files/upload`: writes to File_Store, upserts File_Index row with `processed=false`
    - `DELETE /files/{filename}`: removes from File_Store and File_Index; returns 404 if absent
    - `POST /files/{filename}/process`: delegates to Processor pipeline
    - Use `ErrorResponse` schema for all error responses
    - _Requirements: 3.1–3.3, 4.1–4.4, 5.1–5.2, 6.1_

  - [ ]* 6.2 Write property test for file list includes processed status from SQL_DB (Property 7)
    - **Property 7: File list includes processed status from SQL_DB**
    - **Validates: Requirements 3.1, 3.2**

  - [ ]* 6.3 Write unit tests for file router endpoints
    - Test upload, list, delete, and process with mocked store and DB
    - Test 404 on delete of non-existent file
    - Test overwrite behavior on duplicate upload
    - _Requirements: 4.1–4.4, 5.1–5.2_

- [x] 7. Checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 8. File processor pipeline
  - [x] 8.1 Implement `backend/processor/pipeline.py` with `run_pipeline(filename, file_store, db_session)` that: reads file from File_Store, sets `processed=processing`, runs stubbed extraction, sets `processed=true` on success or `processed=error` on exception (storing error detail in `metadata_json["error"]`)
    - _Requirements: 6.1–6.4_

  - [ ]* 8.2 Write property test for processing status transitions (Property 6)
    - **Property 6: Processing status transitions are correct**
    - **Validates: Requirements 6.2, 6.4**

  - [ ]* 8.3 Write unit tests for processor pipeline
    - Test success path: status transitions `false` → `processing` → `true`
    - Test failure path: status transitions `false` → `processing` → `error`, error stored in metadata
    - _Requirements: 6.2–6.4_

- [x] 9. LangGraph agent
  - [x] 9.1 Implement `backend/agent/graph.py` with a `StateGraph` containing `input_node`, `llm_node`, and `output_node`
    - `llm_node` calls Google Gemini via `langchain-google-genai`
    - In-memory session history dict keyed by `session_id`
    - Gemini API errors caught in `llm_node` and returned as user-facing error messages
    - _Requirements: 1.3, 1.6, 2.1–2.2_

  - [ ]* 9.2 Write property test for message round trip (Property 1)
    - **Property 1: Message round trip**
    - **Validates: Requirements 1.2, 1.3**

  - [ ]* 9.3 Write property test for conversation history is session-scoped (Property 2)
    - **Property 2: Conversation history is session-scoped**
    - **Validates: Requirements 1.6**

- [x] 10. Chat router endpoints
  - [x] 10.1 Implement `backend/routers/chat.py` with `POST /chat/message` and `GET /chat/history/{session_id}`
    - `POST /chat/message`: accepts `MessageRequest`, invokes agent, returns `MessageResponse`
    - `GET /chat/history/{session_id}`: returns conversation history list
    - LangGraph errors caught and returned as `500` with `ErrorResponse`
    - _Requirements: 1.1–1.5_

  - [ ]* 10.2 Write unit tests for chat router
    - Test message endpoint with mocked agent
    - Test history endpoint
    - Test error propagation (agent failure → 500 + ErrorResponse)
    - _Requirements: 1.2–1.5_

  - [x] 10.3 Register both routers (`/chat`, `/files`) in `backend/main.py`
    - _Requirements: 1.1, 3.1_

- [x] 11. Checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 12. React frontend — ChatPanel component
  - [x] 12.1 Implement `frontend/src/components/ChatPanel.jsx`
    - Textarea input + send button
    - Scrollable conversation history list
    - Loading spinner while awaiting response (`isLoading` state)
    - Error banner on failure
    - `session_id` UUID generated on mount stored in component state
    - Calls `POST /chat/message` via axios
    - _Requirements: 1.1, 1.2, 1.4, 1.5_

- [x] 13. React frontend — FileExplorerPanel component
  - [x] 13.1 Implement `frontend/src/components/FileExplorerPanel.jsx`
    - File list table with columns: name, size, upload date, processed status badge
    - Upload button wired to hidden `<input type="file" multiple>`; calls `POST /files/upload`
    - Per-row Delete button calling `DELETE /files/{filename}`
    - Per-row Process button calling `POST /files/{filename}/process`
    - Per-row processing spinner while processing
    - Error display per row or global banner
    - Fetches file list on mount and after each mutation via `GET /files`
    - _Requirements: 3.1–3.3, 4.1, 4.4, 5.1–5.2, 6.1, 6.3_

- [x] 14. React frontend — App layout and wiring
  - [x] 14.1 Implement `frontend/src/App.jsx` with a two-panel layout: `ChatPanel` on the left, `FileExplorerPanel` on the right; stacked on mobile via CSS media query
    - Configure Vite proxy to forward `/chat` and `/files` requests to `http://localhost:8000`
    - _Requirements: 1.1, 3.1_

- [x] 15. Final checkpoint — Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- All property tests use `hypothesis` with `@settings(max_examples=100)` and a comment `# Feature: ai-chatbot-file-explorer, Property N: <property_text>`
- Unit tests use `pytest-asyncio` + `httpx.AsyncClient` with `ASGITransport`; SQL tests use SQLite `:memory:`
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation before moving to the next phase
