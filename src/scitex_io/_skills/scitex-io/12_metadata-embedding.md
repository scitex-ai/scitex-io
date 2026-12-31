---
description: |
  [TOPIC] Metadata embedding
  [DETAILS] Embed and read provenance metadata in PNG/JPEG/SVG/PDF
  figure files so they carry their own experiment history.
tags: [scitex-io-metadata-embedding, scitex-io, scitex-package]
---

# Metadata Embedding

Embed experiment provenance directly into figure files so they carry their own history.

## API

Place an existing PNG named `figure.png` in the working directory. Use a
copy to keep the original file unchanged.

```python
from scitex_io import embed_metadata, read_metadata, has_metadata

# Embed
embed_metadata("figure.png", {
    "experiment": "exp_042",
    "model": "resnet50",
    "accuracy": 0.94,
    "timestamp": "2026-03-11",
})

# Read back
meta = read_metadata("figure.png")  # → dict or None
assert meta["experiment"] == "exp_042"

# Check
assert has_metadata("figure.png")
```

## Supported formats

| Format | Storage method |
|--------|---------------|
| PNG | tEXt chunks |
| JPEG | EXIF ImageDescription field |
| SVG | `<metadata>` element (scitex namespace) |
| PDF | JSON in the `/Subject` field of the Info dictionary (not XMP) |

## Behavior

- Metadata dict must be JSON-serializable
- NumPy arrays auto-converted via `.tolist()`
- Files modified in-place
- `has_metadata()` returns `False` on any error (never raises)
- `read_metadata()` returns `None` if no metadata found
- Pass the path returned by `sio.save()` to `embed_metadata()` when you want to
  store a specific dictionary inside the saved file.
