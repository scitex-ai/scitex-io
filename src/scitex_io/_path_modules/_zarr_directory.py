"""Check directory contents before replacing a Zarr node."""

import re


def check_zarr_directory(directory, opener):
    """Refuse to replace a node containing unrelated or unreadable entries."""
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
        if metadata.zarr_format == 2:
            _refuse_pickle(directory, metadata)
        outer_chunks = getattr(node, "shards", None) or node.chunks
        bounds = tuple(
            (size + chunk - 1) // chunk for size, chunk in zip(node.shape, outer_chunks)
        )

    for entry in directory.iterdir():
        if entry.is_symlink():
            _foreign(entry)
        if entry.name in reserved and entry.is_file():
            if entry.name == ".zmetadata":
                _check_consolidated_metadata(directory, entry)
            continue
        if is_array:
            _check_chunk_path(entry, directory, node, bounds, outer_chunks)
            continue
        child = node.get(entry.name) if entry.is_dir() else None
        if child is None:
            _foreign(entry)
        _check_node(entry, child)


def _refuse_pickle(directory, metadata):
    # Older numcodecs versions can unpickle objects when decoding a chunk.
    codecs = (metadata.compressor, *(metadata.filters or ()))
    if any(codec is not None and codec.codec_id == "pickle" for codec in codecs):
        raise ValueError(
            f"Cannot overwrite Zarr data requiring Pickle decoding: {directory}"
        )


def _check_chunk_path(entry, directory, node, bounds, outer_chunks):
    if entry.is_symlink():
        _foreign(entry)
    if entry.is_dir():
        children = list(entry.iterdir())
        if not children:
            _foreign(entry)
        for child in children:
            _check_chunk_path(child, directory, node, bounds, outer_chunks)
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
    if not entry.is_file() or node.metadata.encode_chunk_key(coords) != key:
        _foreign(entry)
    _check_payload(entry, node, outer_chunks)


def _check_consolidated_metadata(directory, entry):
    try:
        from zarr import open_group
    except ImportError as error:
        raise ValueError("Cannot validate Zarr metadata without Zarr") from error

    try:
        open_group(directory, mode="r", zarr_format=2, use_consolidated=True)
    except Exception as error:
        raise ValueError(
            f"Cannot overwrite Zarr data containing unreadable metadata: {entry}"
        ) from error


def _check_payload(entry, node, outer_chunks):
    try:
        from zarr.core.array_spec import ArrayConfig, ArraySpec
        from zarr.core.buffer import default_buffer_prototype
        from zarr.core.sync import sync
    except ImportError as error:
        raise ValueError("Cannot validate Zarr chunks without Zarr") from error

    array = node._async_array
    metadata = node.metadata
    prototype = default_buffer_prototype()

    # Decode the physical file in full. Ordinary array reads may only fetch
    # the selected portion of a shard, leaving other bytes unchecked.
    try:
        order = metadata.order if metadata.zarr_format == 2 else "C"
        config = ArrayConfig.from_dict({"order": order})
        spec = ArraySpec(
            outer_chunks, metadata.dtype, metadata.fill_value, config, prototype
        )
        buffer = prototype.buffer.from_bytes(entry.read_bytes())
        sync(array.codec_pipeline.decode([(buffer, spec)]))
    except Exception as error:
        raise ValueError(
            f"Cannot overwrite Zarr data containing an unreadable chunk: {entry}"
        ) from error


def _foreign(path):
    raise ValueError(
        f"Cannot overwrite Zarr data containing an unrelated entry: {path}"
    )
