---
description: |
  [TOPIC] Custom formats
  [DETAILS] Two-tier format registry: register savers and loaders for
  your own file extensions, or override the built-in ones.
tags: [scitex-io-custom-formats, scitex-io, scitex-package]
---

# Custom Formats

```python
from pathlib import Path
import scitex_io as sio

# Decorator form
@sio.register_saver(".custom")
def save_custom(obj, path, **kwargs):
    Path(path).write_text(obj, encoding="utf-8")

@sio.register_loader(".custom")
def load_custom(path, **kwargs):
    return Path(path).read_text(encoding="utf-8")

path = sio.save("hello", "message.custom")
assert sio.load(path) == "hello"

# Direct form
sio.register_saver(".alternate", save_custom)
sio.register_loader(".alternate", load_custom)
path = sio.save("hello", "message.alternate")
assert sio.load(path) == "hello"
```

- **Built-in** handlers: registered at import (lower priority)
- **User** handlers: override built-ins (higher priority)
- `unregister_saver(ext)` / `unregister_loader(ext)` to remove
- `list_formats()` shows both tiers
