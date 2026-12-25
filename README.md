# MediaCompress (Phase 1: Core Engine & CLI)

Image and video compression tool in `C:\projects\showcase\image-compression`.

## Setup

```powershell
.\.venv\Scripts\Activate.ps1
```

## CLI Usage

```powershell
# List built-in presets
compress presets

# Inspect a folder
compress inspect C:\path\to\media

# Dry-run with a preset
compress run C:\path\to\media --preset web --dry-run

# Compress images to WebP with custom renaming
compress run C:\path\to\photos --format webp --quality 80 --rename "{name}_min.{ext}"

# Compress videos with H.264 CRF 24
compress run C:\path\to\videos --type video --crf 24 --max-width 1920
```
