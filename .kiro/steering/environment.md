# Environment Rules

## Conda Environment
- This project runs in the `kiro-playground` conda environment
- All Python dependencies are installed there, NOT in `base`
- Never use `subprocess` or shell commands to run Python — it will default to `base` and fail
- Never spawn new terminals to check Python versions, run diagnostics, or test imports
- Use `getDiagnostics` tool for code issues instead of shell commands

## Terminal Behavior
- Every new terminal Kiro spawns defaults to `base` conda env — this is a known limitation
- The `.vscode/settings.json` configures terminals to auto-activate `kiro-playground` on open
- For any Python execution needed at runtime, use in-process calls (import and call directly), not subprocess

## Data Paths
- All local data lives at the workspace root under `data/` (i.e. `./data/files`, `./data/db.sqlite3`, `./data/chroma`)
- Do NOT change these to absolute paths or paths relative to `backend/`
- Alembic migrations run in-process via the Alembic Python API (not subprocess)

## Security
- NEVER put API keys, passwords, or secrets in any file that is not git-ignored
- `.env` is git-ignored — all secrets go there only
- `.env.example` is the only env-related file committed — it must have empty values only
- Never hardcode credentials, tokens, or keys anywhere in source code
