"""Check directory contents before replacing a Zarr node."""

import re


def check_zarr_directory(directory, opener):
    """Refuse to replace entries outside the node's metadata and chunks."""
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError(
            f"Cannot replace a non-directory Zarr destination: {directory}"
        )
    if not any(directory.iterdir()):
        return
    try:
        node = opener(directory, mode="r", use_consolidated=False)
    except (ValueError, OSError) as error:
        raise ValueError(
            f"Cannot overwrite a directory that is not a Zarr node: {directory}"
        ) from error
    _check_node(directory, node)


def _check_node(directory, node):
    metadata = node.metadata
    is_array = hasattr(metadata, "encode_chunk_key")
    if metadata.zarr_format == 3:
        reserved = {"zarr.json"}
    elif is_array:
        reserved = {".zarray", ".zattrs"}
    else:
        reserved = {".zgroup", ".zattrs", ".zmetadata"}
    if is_array:
        outer_chunks = getattr(node, "shards", None) or node.chunks
        bounds = tuple(
            (size + chunk - 1) // chunk for size, chunk in zip(node.shape, outer_chunks)
        )

    for entry in directory.iterdir():
        if entry.is_symlink():
            _foreign(entry)
        if entry.name in reserved and entry.is_file():
            continue
        if is_array:
            _check_chunk_path(entry, directory, metadata, bounds)
            continue
        child = node.get(entry.name) if entry.is_dir() else None
        if child is None:
            _foreign(entry)
        _check_node(entry, child)


def _check_chunk_path(entry, directory, metadata, bounds):
    if entry.is_symlink():
        _foreign(entry)
    if entry.is_dir():
        children = list(entry.iterdir())
        if not children:
            _foreign(entry)
        for child in children:
            _check_chunk_path(child, directory, metadata, bounds)
        return
    key = entry.relative_to(directory).as_posix()
    coords = ()
    if bounds:
        parts = re.split(r"[/.]", key.removeprefix("c/").removeprefix("c."))
        if len(parts) != len(bounds) or not all(
            part.isascii() and part.isdigit() for part in parts
        ):
            _foreign(entry)
        coords = tuple(int(part) for part in parts)
        if any(coord >= bound for coord, bound in zip(coords, bounds)):
            _foreign(entry)
    if not entry.is_file() or metadata.encode_chunk_key(coords) != key:
        _foreign(entry)


def _foreign(path):
    raise ValueError(
        f"Cannot overwrite Zarr data containing an unrelated entry: {path}"
    )
