# Requirements Document

## Introduction

A web application with two main sections: a chatbot UI connected to a LangGraph-based Python backend agent (using Google Gemini), and a file explorer UI for uploading and managing files stored locally or in cloud object storage (S3/GCS). Four databases (SQL, vector, graph, MongoDB) support the system and are each switchable between local and remote via environment configuration. File processing is tracked in the SQL database, with a "Process" button to trigger processing pipelines. When remote credentials are absent, the system automatically provisions and starts local service equivalents — SQLite for SQL, ChromaDB for vector, TinkerGraph (via Gremlin-Python) for graph, mongomock for MongoDB, and a local filesystem folder for file storage — so the application works out of the box with zero configuration.

## Glossary

- **Web_App**: The full-stack web application consisting of a frontend and backend.
- **Chatbot_UI**: The frontend chat interface through which users interact with the agent.
- **Agent**: The LangGraph-based Python backend agent that processes user messages using Google Gemini.
- **File_Explorer_UI**: The frontend interface for uploading, listing, and managing files.
- **File_Store**: The storage location for raw files — either a local folder, an S3 bucket, or a GCS bucket, as configured.
- **SQL_DB**: The SQL database used to store the file index (filename, processed status, metadata).
- **Vector_DB**: The vector database used for RAG-based semantic search (data extraction to be implemented later).
- **Graph_DB**: The Gremlin-compatible graph database used for RAG (data extraction to be implemented later).
- **Mongo_DB**: The MongoDB instance used for general document storage.
- **File_Index**: The SQL_DB table tracking each file's name, processed status, and metadata.
- **Config**: The environment configuration loaded from a `.env` file at startup.
- **Processor**: The backend component that executes file processing pipelines.
- **Local_SQLite**: A SQLite database file created on disk and used as the SQL_DB when no `SQL_DATABASE_URL` is configured.
- **Local_VectorDB**: A ChromaDB instance initialized in persistent local mode and used as the Vector_DB when no `VECTOR_DB_URL` is configured.
- **Local_GraphDB**: A TinkerGraph instance accessed via Gremlin-Python and used as the Graph_DB when no `GRAPH_DB_URL` is configured.
- **Local_MongoDB**: A mongomock in-memory MongoDB instance used as the Mongo_DB when no `MONGODB_URL` is configured.
- **Local_FileFolder**: A filesystem directory created on disk and used as the File_Store when no `FILE_STORE` or required cloud credentials are configured.

---

## Requirements

### Requirement 1: Chatbot Conversation

**User Story:** As a user, I want to send messages to an AI agent and receive responses, so that I can have natural language conversations.

#### Acceptance Criteria

1. THE Chatbot_UI SHALL display a message input field and a scrollable conversation history.
2. WHEN a user submits a message, THE Chatbot_UI SHALL send the message to the Agent and display the response in the conversation history.
3. WHEN the Agent receives a message, THE Agent SHALL generate a response using Google Gemini and return it to the Chatbot_UI.
4. WHILE the Agent is generating a response, THE Chatbot_UI SHALL display a loading indicator.
5. IF the Agent fails to generate a response, THEN THE Chatbot_UI SHALL display an error message to the user.
6. THE Agent SHALL maintain conversation history within a session so that follow-up messages are contextually aware.

---

### Requirement 2: Agent Configuration

**User Story:** As a developer, I want the agent to load its API key from the environment, so that credentials are not hardcoded.

#### Acceptance Criteria

1. WHEN the Agent starts, THE Agent SHALL load the Google Gemini API key from the `GEMINI_API_KEY` environment variable defined in the `.env` file.
2. IF the `GEMINI_API_KEY` environment variable is absent or empty, THEN THE Agent SHALL refuse to start and log a descriptive error message.

---

### Requirement 3: File Explorer — List Files

**User Story:** As a user, I want to see all files in the configured file store, so that I can manage my uploaded files.

#### Acceptance Criteria

1. WHEN the File_Explorer_UI loads, THE File_Explorer_UI SHALL request the file list from the backend and display each file's name, size, upload date, and processed status.
2. THE File_Explorer_UI SHALL retrieve processed status for each file from the File_Index in the SQL_DB.
3. IF the File_Store is unavailable, THEN THE File_Explorer_UI SHALL display an error message indicating the file store cannot be reached.

---

### Requirement 4: File Explorer — Upload Files

**User Story:** As a user, I want to upload files through the UI, so that they are stored in the configured file store.

#### Acceptance Criteria

1. WHEN a user selects one or more files and confirms the upload, THE File_Explorer_UI SHALL send the files to the backend for storage.
2. WHEN the backend receives uploaded files, THE Web_App SHALL write each file to the File_Store and create a corresponding entry in the File_Index with `processed = false`.
3. IF a file with the same name already exists in the File_Store, THEN THE Web_App SHALL overwrite the existing file and update the File_Index entry.
4. IF an upload fails, THEN THE Web_App SHALL return a descriptive error and THE File_Explorer_UI SHALL display it to the user.

---

### Requirement 5: File Explorer — Delete Files

**User Story:** As a user, I want to delete files from the file store, so that I can remove files I no longer need.

#### Acceptance Criteria

1. WHEN a user requests deletion of a file, THE Web_App SHALL remove the file from the File_Store and delete the corresponding entry from the File_Index.
2. IF the file does not exist in the File_Store, THEN THE Web_App SHALL return a descriptive error and THE File_Explorer_UI SHALL display it to the user.

---

### Requirement 6: File Processing

**User Story:** As a user, I want to trigger processing of uploaded files, so that they are prepared for use in downstream pipelines.

#### Acceptance Criteria

1. WHEN a user clicks the "Process" button for a file, THE Web_App SHALL invoke the Processor for that file.
2. WHEN the Processor completes successfully, THE Web_App SHALL update the file's `processed` status to `true` in the File_Index.
3. WHILE a file is being processed, THE File_Explorer_UI SHALL display a processing indicator for that file.
4. IF the Processor encounters an error, THEN THE Web_App SHALL set the file's `processed` status to `error` in the File_Index and THE File_Explorer_UI SHALL display the error state.
5. THE File_Index SHALL store at minimum: filename, file size, upload timestamp, processed status, and a metadata JSON field.

---

### Requirement 7: File Store Configuration

**User Story:** As a developer, I want to configure the file store via environment variables, so that I can switch between local storage and cloud storage without code changes.

#### Acceptance Criteria

1. WHEN the Web_App starts, THE Config SHALL determine the active File_Store by reading the `FILE_STORE` environment variable, accepting values `local`, `s3`, or `gcs`.
2. WHERE `FILE_STORE=s3`, THE Web_App SHALL use the S3 bucket specified by `S3_BUCKET_NAME` and authenticate using `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY`.
3. WHERE `FILE_STORE=gcs`, THE Web_App SHALL use the GCS bucket specified by `GCS_BUCKET_NAME` and authenticate using `GOOGLE_APPLICATION_CREDENTIALS`.
4. IF `FILE_STORE` is not set or the required credentials for the configured store are absent, THEN THE Web_App SHALL create the Local_FileFolder at the path specified by `LOCAL_FILE_PATH` (defaulting to `./data/files`) if it does not already exist, use it as the active File_Store, and log a warning identifying the fallback path.

---

### Requirement 8: SQL Database Configuration

**User Story:** As a developer, I want to configure the SQL database via environment variables, so that I can switch between a local and remote instance.

#### Acceptance Criteria

1. WHEN the Web_App starts, THE Config SHALL read `SQL_DATABASE_URL` to determine the SQL_DB connection.
2. IF `SQL_DATABASE_URL` is not set, THEN THE Web_App SHALL initialize a Local_SQLite database file at the path specified by `LOCAL_SQLITE_PATH` (defaulting to `./data/db.sqlite3`), create the file if it does not exist, and use it as the active SQL_DB, logging a warning identifying the fallback path.
3. WHEN the Web_App starts, THE Web_App SHALL run any pending SQL_DB migrations to ensure the schema is up to date.

---

### Requirement 9: Vector Database Configuration

**User Story:** As a developer, I want to configure the vector database via environment variables, so that I can switch between a local and remote instance.

#### Acceptance Criteria

1. WHEN the Web_App starts, THE Config SHALL read `VECTOR_DB_URL` to determine the Vector_DB connection.
2. IF `VECTOR_DB_URL` is not set, THEN THE Web_App SHALL initialize a Local_VectorDB using ChromaDB in persistent mode with its data directory at the path specified by `LOCAL_VECTOR_PATH` (defaulting to `./data/chroma`), create the directory if it does not exist, and use it as the active Vector_DB, logging a warning identifying the fallback path.

---

### Requirement 10: Graph Database Configuration

**User Story:** As a developer, I want to configure the Gremlin-compatible graph database via environment variables, so that I can switch between a local and remote instance.

#### Acceptance Criteria

1. WHEN the Web_App starts, THE Config SHALL read `GRAPH_DB_URL` to determine the Graph_DB connection.
2. THE Web_App SHALL connect to the Graph_DB using the Gremlin protocol.
3. IF `GRAPH_DB_URL` is not set, THEN THE Web_App SHALL initialize a Local_GraphDB by starting an in-process TinkerGraph instance via Gremlin-Python, and use it as the active Graph_DB, logging a warning identifying the fallback.

---

### Requirement 11: MongoDB Configuration

**User Story:** As a developer, I want to configure MongoDB via environment variables, so that I can switch between a local and remote instance.

#### Acceptance Criteria

1. WHEN the Web_App starts, THE Config SHALL read `MONGODB_URL` to determine the Mongo_DB connection.
2. IF `MONGODB_URL` is not set, THEN THE Web_App SHALL initialize a Local_MongoDB using mongomock as an in-process MongoDB-compatible instance, and use it as the active Mongo_DB, logging a warning identifying the fallback.

---

### Requirement 12: Local Service Provisioning at Startup

**User Story:** As a developer, I want the system to automatically provision and start all required local services when remote credentials are missing, so that the application works out of the box with zero configuration.

#### Acceptance Criteria

1. WHEN the Web_App starts and `SQL_DATABASE_URL` is not set, THE Web_App SHALL create and open the Local_SQLite file before accepting any requests.
2. WHEN the Web_App starts and `VECTOR_DB_URL` is not set, THE Web_App SHALL create the ChromaDB persistent directory and initialize the Local_VectorDB client before accepting any requests.
3. WHEN the Web_App starts and `GRAPH_DB_URL` is not set, THE Web_App SHALL start the in-process TinkerGraph Local_GraphDB and verify the Gremlin traversal source is ready before accepting any requests.
4. WHEN the Web_App starts and `MONGODB_URL` is not set, THE Web_App SHALL initialize the mongomock Local_MongoDB instance before accepting any requests.
5. WHEN the Web_App starts and no cloud File_Store is configured, THE Web_App SHALL create the Local_FileFolder directory before accepting any requests.
6. WHEN the Web_App starts, THE Web_App SHALL log the active backend for each of File_Store, SQL_DB, Vector_DB, Graph_DB, and Mongo_DB, indicating whether each is local or remote.
7. THE Web_App SHALL complete startup and serve requests when all five services are running in local mode simultaneously.
