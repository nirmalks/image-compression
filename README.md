# MediaCompress

A local image and video compression tool powered by a shared Python core (`Pillow` + `FFmpeg`), with both a **CLI** (`mediacompress` / `compress`) and a **Local Web UI** (FastAPI + React/Vite).

## Features

- **Image Compression**: `JPEG`, `PNG` (lossless optimization), `WebP`, `AVIF`, and `HEIC/HEIF` input support with EXIF orientation normalization, ICC color profile preservation, RGBA→JPEG transparency flattening, and animated GIF/WebP support.
- **Video Compression**: `H.264`, `H.265/HEVC`, `VP9`, and `AV1` via `FFmpeg` (with automatic discovery and `imageio-ffmpeg` fallback).
- **Safe Output Handling**: Never overwrites originals by default. Writes to a sibling `compressed/` folder (or custom `--output`), uses atomic temporary-file replacement after output validation, and cleans up incomplete files on error or cancellation.
- **Recursive Subfolder Mirroring**: Pass `--recursive` (`-R`) to scan subfolders and preserve the exact directory structure in the output folder.
- **Flexible Renaming**: Template tokens `{name}`, `{ext}`, `{quality}`, `{resolution}`, `{date}`, and `{index}` with `increment`, `skip`, or `overwrite` conflict handling.

---

## Setup

### 1. Python Environment (CLI)

```powershell
cd C:\projects\showcase\image-compression
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
```

### 2. Web UI Dependencies (Optional)

```powershell
# Install FastAPI + Uvicorn backend dependencies
pip install -e ".[web]"

# Build the React + Vite frontend
cd web
npm install
npm run build
cd ..
```

---

## CLI Usage

Activate `.venv` first (or invoke `.\.venv\Scripts\mediacompress.exe` directly):

```powershell
# Check Python, Pillow, image formats, FFmpeg, and available video encoders
mediacompress doctor

# List and inspect built-in presets (web, social, archive)
mediacompress presets list
mediacompress presets show web

# Inspect files or folders (add --recursive / -R for subfolders)
mediacompress inspect C:\path\to\media --recursive

# Preview outputs without modifying any files
mediacompress run C:\path\to\media --recursive --preset web --dry-run
```

### Common Compression Commands

```powershell
# Compress images recursively into compressed/ while preserving subfolder structure
mediacompress run C:\path\to\photos --recursive --format webp --quality 75 --rename "{name}.{ext}"

# Compress to a custom output folder
mediacompress run C:\path\to\photos -R --output D:\CompressedPhotos --preset web

# Compress only files matching a pattern
mediacompress run C:\path\to\photos -R --include "*.png" --format webp --quality 80

# Compress videos with H.264 CRF 24 and max width 1920px
mediacompress run C:\path\to\videos -R --type video --codec libx264 --crf 24 --max-width 1920
```

> **Tip:** Always use `{ext}` in `--rename` (e.g., `"{name}_min.{ext}"`) instead of hardcoding `.jpg` when converting formats like `--format webp`, so the filename extension matches the encoded format.

### Key CLI Flags

| Flag | Description |
| --- | --- |
| `--recursive`, `-R` | Scan subfolders recursively and mirror folder structure in output (default: off) |
| `--preset`, `-p` | Use a built-in preset: `web`, `social`, or `archive` |
| `--type` | Filter by `image` or `video` |
| `--format`, `-f` | Target image format: `jpeg`, `png`, `webp`, `avif` |
| `--quality`, `-q` | Image quality (`1–100`) |
| `--codec` | Video codec: `libx264`, `libx265`, `libvpx-vp9`, `libaom-av1` |
| `--crf` | Video quality CRF (`0–51`, lower = higher quality) |
| `--max-width` / `--max-height` | Resize preserving aspect ratio |
| `--rename`, `-r` | Output filename template (`{name}`, `{ext}`, `{quality}`, `{resolution}`, `{date}`, `{index}`) |
| `--output`, `-o` | Custom output directory |
| `--on-conflict` | `increment` (default), `skip`, or `overwrite` |
| `--strip-metadata` / `--keep-metadata` | Strip or keep EXIF metadata |
| `--dry-run` | Preview output paths and conflicts without writing files |

---

## Running the Web UI

### Single-Command Mode (Built Frontend)

If you ran `npm run build` in `web/`, FastAPI serves the UI directly on `localhost`:

```powershell
cd C:\projects\showcase\image-compression
.\.venv\Scripts\uvicorn.exe api.server:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

### Development Mode (Hot Reload)

Run the API and Vite dev server in two terminals:

```powershell
# Terminal 1: FastAPI backend
cd C:\projects\showcase\image-compression
.\.venv\Scripts\uvicorn.exe api.server:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Vite frontend
cd C:\projects\showcase\image-compression\web
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## Running Tests

```powershell
pip install -e ".[web,dev]"
pytest -v
```
