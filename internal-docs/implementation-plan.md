# Image & Video Compression Tool — Implementation Plan (v2)

**Project Location:** `C:\projects\showcase\image-compression`  
**Architecture Principle:** **One engine, multiple interfaces** — a shared Python `core/` engine powers the CLI directly, and powers the React/Vite Web UI and `pywebview` Desktop app through FastAPI.

---

## Project Structure

```text
image-compression/
├── core/
│   ├── models.py              # Shared Pydantic domain models
│   ├── exceptions.py          # Domain-specific exceptions
│   ├── scanner.py             # File/folder discovery, metadata, include/exclude
│   ├── image/
│   │   ├── processor.py       # Pillow compression, transparency, validation
│   │   ├── formats.py         # Runtime format/encoder capability checks
│   │   └── metadata.py        # EXIF orientation, ICC profiles, metadata strip/keep
│   ├── video/
│   │   ├── ffmpeg.py          # Executable discovery, version & encoder checks
│   │   ├── command_builder.py # FFmpeg CLI argument builder (-progress pipe:1)
│   │   ├── executor.py        # Subprocess execution, cancellation, temp validation
│   │   └── progress.py        # Machine-readable -progress pipe:1 parser
│   ├── renamer.py             # Template renaming & conflict resolution
│   ├── output.py              # Atomic temp-file writes & path safety guards
│   ├── presets.py             # Built-in compression profiles
│   └── runner.py              # Concurrent batch orchestration & cancellation
├── cli/
│   └── main.py                # Typer + Rich CLI (`mediacompress` / `compress`)
├── api/                       # Phase 2: FastAPI (localhost-only)
│   ├── server.py
│   ├── routes/
│   │   ├── scan.py
│   │   └── jobs.py
│   └── services/
│       └── job_manager.py     # In-memory job state, concurrency, cancellation, SSE
├── web/                       # Phase 2: React + Vite + Tailwind UI
├── tests/
│   ├── unit/
│   └── integration/
├── internal-docs/
│   └── implementation-plan.md
├── pyproject.toml
└── README.md
```

---

## Key Architectural Guarantees

### 1. File Safety (First-Class)
- **Default output**: Separate `compressed/` sibling folder; never overwrite originals by default.
- **Atomic writes**: Write to a temporary file in the target directory, validate the output (e.g., reopen image / verify non-empty video), and only then `os.replace` into the final destination.
- **Failure & cancellation**: Delete incomplete temporary files; always preserve original media.
- **Path guards**: Detect identical input/output paths and skip generated `compressed/` directories during scans.

### 2. FFmpeg Integration
- **Discovery order**: (1) Explicit configured path → (2) System `PATH` → (3) Bundled `imageio-ffmpeg` fallback.
- **Runtime encoder checks**: Query `ffmpeg -encoders` so the CLI/UI never assumes unavailable codecs.
- **Machine-readable progress**: Use `-progress pipe:1` rather than scraping stderr text.

### 3. Image Processing
- Explicit handling of EXIF orientation, ICC color profiles, RGBA→JPEG transparency flattening, animated GIF/WebP, PNG optimization, and output reopen validation.

### 4. CLI & Diagnostics
- Commands: `mediacompress run`, `mediacompress inspect` (reports formats, dimensions, durations — no misleading savings guesses), `mediacompress presets list`, `mediacompress presets show <name>`, `mediacompress doctor`, `mediacompress version`.

### 5. Phase 2 & 3 Scope (Modular Monolith — No Overengineering)
- **Phase 2 (Local Web UI)**: FastAPI bound to `127.0.0.1` only, in-memory `JobManager` with thread pool + SSE (`POST /api/jobs`, `GET /api/jobs/{id}`, `POST /api/jobs/{id}/cancel`, `GET /api/jobs/{id}/events`), native OS picker, React + Vite UI. No Docker, Redis, Celery, or WebSockets.
- **Phase 3 (Desktop Packaging)**: `pywebview` + PyInstaller executable with `mediacompress doctor` diagnostics.
