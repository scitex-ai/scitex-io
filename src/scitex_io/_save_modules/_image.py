#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-05-18 14:52:34 (ywatanabe)"
# ----------------------------------------
import os

__FILE__ = __file__
__DIR__ = os.path.dirname(__FILE__)
# ----------------------------------------

import io as _io
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

import scitex_logging as slogging
from scitex_dev import try_import_optional

from .._path_modules._publication_lock import publication_lock
from ._pillow import write_picture

plotly = try_import_optional("plotly")
Image = try_import_optional("PIL.Image")
PngImagePlugin = try_import_optional("PIL.PngImagePlugin")

logger = slogging.getLogger(__name__)


def _is_plotly_figure(obj) -> bool:
    """Safe plotly.Figure check that works when plotly is not installed."""
    if plotly is None:
        return False
    return isinstance(obj, plotly.graph_objs.Figure)


def _is_pil_image(obj) -> bool:
    """Safe PIL.Image.Image check that works when PIL is not installed."""
    if Image is None:
        return False
    return isinstance(obj, Image.Image)


# Keys accepted by ``matplotlib.figure.Figure.savefig``. Any other kwargs
# that reach ``save_image`` from ``stx.io.save`` (e.g. ``verbose``,
# ``track``, ``no_csv``, internal scitex flags) must be filtered out
# before being forwarded, otherwise matplotlib raises TypeError.
#
# ``metadata`` is deliberately EXCLUDED: stx.io.save auto-collects a
# nested dict of scitex-specific metadata for the JSON sidecar, and
# matplotlib's savefig ``metadata`` kwarg expects a flat dict[str, str]
# that it writes into the PNG chunk headers. Forwarding the nested
# scitex dict crashes matplotlib with ``'dict' object has no attribute
# 'encode'``. The scitex metadata still reaches disk through the
# separate ``_save_metadata_json`` path.
_MPL_SAVEFIG_KEYS = frozenset(
    {
        "transparent",
        "dpi",
        "format",
        "bbox_inches",
        "pad_inches",
        "facecolor",
        "edgecolor",
        "backend",
        "orientation",
        "papertype",
        "bbox_extra_artists",
        "pil_kwargs",
    }
)


def _mpl_savefig_kwargs(kwargs):
    return {k: v for k, v in kwargs.items() if k in _MPL_SAVEFIG_KEYS}


# Recipe-save kwargs accepted by figrecipe's RecordingFigure.savefig() (NOT by
# matplotlib's savefig). Forwarded only when the object is a RecordingFigure, so
# callers can control the recipe/CSV layout (e.g. csv_format="single") through
# stx.io.save without crashing plain matplotlib figures.
_FIGRECIPE_SAVEFIG_KEYS = frozenset(
    {
        "save_recipe",
        "include_data",
        "data_format",
        "csv_format",
        "validate",
        "validate_mse_threshold",
        "validate_error_level",
        "save_hitmap",
        "image_format",
    }
)


def _is_recording_figure(obj) -> bool:
    """True for a figrecipe RecordingFigure (its savefig takes recipe kwargs)."""
    return hasattr(obj, "save_recipe") and hasattr(obj, "savefig")


def _figrecipe_savefig_kwargs(obj, kwargs):
    if not _is_recording_figure(obj):
        return {}
    return {k: v for k, v in kwargs.items() if k in _FIGRECIPE_SAVEFIG_KEYS}


def stages_recipe(obj, spath):
    """Whether the image writer stages the picture and its recipe together."""
    return _is_recording_figure(obj) and Path(spath).suffix.lower() in {
        ".png",
        ".svg",
        ".pdf",
        ".tiff",
        ".tif",
    }


def _savefig(obj, spath, *, before_publish=None, **kwargs):
    """Let the figure, or the figure of these axes, write itself to ``spath``."""
    if not _is_recording_figure(obj):
        try:
            obj.savefig(spath, **kwargs)
        except Exception:
            obj.figure.savefig(spath, **kwargs)
        return
    target = Path(spath)
    # Keep the original basename so references between staged sidecars are unchanged.
    with TemporaryDirectory(
        prefix=".figrecipe-", dir=target.parent, ignore_cleanup_errors=True
    ) as folder:
        staged = Path(folder) / target.name
        validation_error = None
        try:
            obj.savefig(str(staged), **kwargs)
        except ValueError as error:
            # FigRecipe checks reproducibility after writing the picture and recipe.
            if (
                not str(error).startswith("Reproducibility validation failed")
                or not staged.with_suffix(".yaml").is_file()
                or not staged.is_file()
            ):
                raise
            validation_error = error
        if before_publish is not None:
            before_publish(str(staged))
        _publish_recipe_files(staged, target)
        if validation_error is not None:
            logger.warning(f"{spath} is saved with its recipe, but: {validation_error}")


def _publish_recipe_files(staged, target):
    """Move only this save's files, with the main picture published last.

    Hold the publication lock through both the final moves and any rollback.
    """
    outputs = sorted(
        staged.parent.rglob("*"),
        key=lambda path: (path == staged, len(path.parts), path),
    )
    destinations = [
        (source, target.parent / source.relative_to(staged.parent))
        for source in outputs
    ]
    with publication_lock(target.parent):
        for source, destination in destinations:
            is_directory = source.is_dir() and not source.is_symlink()
            if destination.exists() and not os.access(destination, os.W_OK):
                raise PermissionError(f"Cannot overwrite {destination}")
            if is_directory and destination.is_symlink():
                raise NotADirectoryError(destination)
            if destination.exists() and destination.is_dir() != is_directory:
                raise FileExistsError(f"Cannot change the file type of {destination}")
        _replace_recipe_files(destinations, target.parent)


def _replace_recipe_files(destinations, folder):
    previous = Path(mkdtemp(prefix=".figrecipe-previous-", dir=folder))
    keep_previous = False
    try:
        # Take every backup before changing any destination.
        for source, destination in destinations:
            if not source.is_dir() or source.is_symlink():
                if os.path.lexists(destination):
                    backup = previous / destination.relative_to(folder)
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    _backup_recipe_file(destination, backup)

        moved = []
        created_directories = []
        try:
            for source, destination in destinations:
                if source.is_dir() and not source.is_symlink():
                    if not destination.exists():
                        destination.mkdir()
                        created_directories.append(destination)
                else:
                    identity = source.lstat()
                    os.replace(source, destination)
                    moved.append((destination, identity))
        except BaseException as error:
            remaining = _restore_recipe_files(
                moved, created_directories, previous, folder
            )
            if remaining:
                keep_previous = True
                details = "\n".join(str(path) for path in remaining)
                message = (
                    f"Could not restore:\n{details}\nEarlier files are in {previous}"
                )
                error.add_note(message)
                logger.error(message)
            raise
    finally:
        if not keep_previous:
            shutil.rmtree(previous, ignore_errors=True)


def _backup_recipe_file(destination, backup):
    if destination.is_symlink():
        backup.symlink_to(os.readlink(destination))
        return
    try:
        os.link(destination, backup)
    except OSError:
        shutil.copy2(destination, backup)


def _restore_recipe_files(moved, created_directories, previous, folder):
    remaining = []
    for path, identity in reversed(moved):
        try:
            if not os.path.samestat(identity, path.lstat()):
                remaining.append(path)
                continue
            backup = previous / path.relative_to(folder)
            if not os.path.lexists(backup):
                path.unlink()
                continue
            try:
                os.replace(backup, path)
            except PermissionError:
                # A folder may become read-only while its files remain writable.
                # Keep the backup until every restoration finishes.
                if backup.is_symlink() or path.is_symlink() or not path.is_file():
                    raise
                shutil.copy2(backup, path)
        except OSError:
            remaining.append(path)
    for path in reversed(created_directories):
        try:
            path.rmdir()
        except OSError:
            remaining.append(path)
    return remaining


def _resolution(image):
    dpi = image.info.get("dpi")
    if not isinstance(dpi, tuple) or len(dpi) != 2:
        return {}
    # A TIFF file can say 0/0, which is not a number, or more than a file can hold.
    return {"dpi": dpi} if all(0 < value < 2**16 for value in dpi) else {}


def _png_options(image):
    """Resolution and texts; Pillow drops them unless they are given."""
    options = _resolution(image)
    if not hasattr(type(image), "text"):
        return options
    shown = image.copy()
    texts = image.text  # in an animation, Pillow reads it to the end for this
    if image.tobytes() != shown.tobytes():
        _put_back(image, shown)
    if not texts:
        return options
    info = PngImagePlugin.PngInfo()
    for name, text in texts.items():
        info.add_text(name, text)
    return {**options, "pnginfo": info}


# What an ICC profile says at byte 16 about the colours it is for.
_PROFILE_OF_MODE = {"RGB": b"RGB ", "L": b"GRAY", "CMYK": b"CMYK"}


def _jpeg_options(image):
    """Resolution and colour profile; Pillow drops them unless they are given."""
    options = _resolution(image)
    profile = image.info.get("icc_profile")
    # Made grey, a picture still has the profile of its earlier colours.
    if profile and profile[16:20] == _PROFILE_OF_MODE.get(image.mode):
        options["icc_profile"] = profile
    return options


def _pictures_in(image):
    """How many pictures the file of ``image`` has, and if the shown one was changed.

    Pillow goes back to the file to count them and forgets what the caller has
    changed in the picture; that is put back.
    """
    if type(image) is Image.Image:
        return 1, False
    shown = image.copy()
    try:
        count = getattr(image, "n_frames", 1)
        if count > 1 and image.tell() == 0:
            # PNG and WebP know the number without going to the file.
            image.seek(1)
            if image.format == "WEBP":  # goes there only when it is loaded
                image.load()
            image.seek(0)
    except (ValueError, OSError, EOFError):
        logger.warning(
            "The file of the picture is closed; if it holds more pictures, only the "
            "current one is saved."
        )
        count = 1
    changed = _pixels_changed(image, shown)
    if changed:
        _put_back(image, shown)
    return count, changed


def _pixels_changed(image, shown):
    return (image.mode, image.getpalette(), image.tobytes()) != (
        shown.mode,
        shown.getpalette(),
        shown.tobytes(),
    )


def _put_back(image, shown):
    image.paste(shown)
    if shown.mode == "P":
        image.putpalette(shown.getpalette())


def _tiff_pages(image):
    """What to save: all pages, unless the caller has turned to a later page."""
    count, changed = _pictures_in(image)
    if count == 1 or image.tell() != 0:
        return image, {}
    if not changed:
        return image, {"save_all": True}
    # Saving all, Pillow would read the first page from the file again.
    first, *others = _copies(image, count)
    return first, {"save_all": True, "append_images": others}


def _copies(image, count):
    """All pictures of ``image``, which shows its first one, maybe changed."""
    copies = [image.copy()]
    for index in range(1, count):
        image.seek(index)
        copies.append(image.copy())
    image.seek(0)
    _put_back(image, copies[0])
    return copies


def _write_png(image, spath):
    """An animated PNG stays one, unless the caller has turned to a later picture."""
    count, _ = _pictures_in(image)
    options = _png_options(image)
    if count == 1 or image.format != "PNG" or image.tell() != 0:
        if count > 1:
            logger.warning(
                f"{spath}: only the current one of {count} pictures is saved."
            )
        write_picture(image, spath, **options)
        return
    first, *others = _copies(image, count)
    # It may begin with a picture that only programs without animation show.
    default = bool(first.info.get("default_image"))
    moving = others if default else [first, *others]
    write_picture(
        first,
        spath,
        save_all=True,
        append_images=others,
        default_image=default,
        duration=[picture.info.get("duration", 0) for picture in moving],
        loop=first.info.get("loop", 0),
        disposal=0,  # Pillow has put each picture together already
        blend=0,
        **options,
    )


def _write_gif(image, spath):
    """Save all pictures, and leave the caller the one that was shown."""
    count, _ = _pictures_in(image)
    if count == 1:
        write_picture(image, spath)
        return
    page, shown = image.tell(), image.copy()
    if image.format == "PNG" and page:
        image.seek(count - 1)  # Pillow goes back only from the last one
        image.load()
    try:
        if image.format == "GIF" and page:
            image.seek(0)
            image.seek(page)
            if _pixels_changed(image, shown):
                # The GIF encoder restarts at frame zero and rereads later frames.
                frames = []
                for index in range(count):
                    image.seek(index)
                    frames.append(shown if index == page else image.copy())
                first, *others = frames
                # These are composited snapshots. Clear a frame before drawing the next.
                write_picture(
                    first, spath, save_all=True, append_images=others, disposal=2
                )
                return
        write_picture(image, spath, save_all=True)
    finally:
        image.seek(page)
        _put_back(image, shown)


def _warn_of_other_pictures(image, spath):
    count, _ = _pictures_in(image)
    if count > 1:
        logger.warning(f"{spath}: only the current one of {count} pictures is saved.")


def save_image(obj, spath, *, before_publish=None, **kwargs):
    ending = spath.lower()
    if stages_recipe(obj, spath):
        extension = Path(ending).suffix
        if extension == ".png":
            options = _mpl_savefig_kwargs(kwargs)
            options.update(_figrecipe_savefig_kwargs(obj, kwargs))
        elif extension in (".tif", ".tiff"):
            options = {"dpi": 300, "format": "tiff"}
        else:
            options = {"format": extension[1:]}
        _savefig(obj, spath, before_publish=before_publish, **options)
        return

    # png
    if ending.endswith(".png"):
        # plotly
        if _is_plotly_figure(obj):
            obj.write_image(file=spath, format="png")
        # PIL image
        elif _is_pil_image(obj):
            _write_png(obj, spath)
        # matplotlib
        else:
            savefig_kwargs = _mpl_savefig_kwargs(kwargs)
            _savefig(obj, spath, **savefig_kwargs)
        del obj

    # tiff
    elif ending.endswith(".tiff") or ending.endswith(".tif"):
        # PIL image
        if _is_pil_image(obj):
            first, options = _tiff_pages(obj)
            write_picture(first, spath, **options)
        # matplotlib
        else:
            _savefig(obj, spath, dpi=300, format="tiff")

        del obj

    # jpeg
    elif ending.endswith(".jpeg") or ending.endswith(".jpg"):
        buf = _io.BytesIO()

        # plotly
        if _is_plotly_figure(obj):
            obj.write_image(buf, format="png")
            buf.seek(0)
            img = Image.open(buf)
            write_picture(img.convert("RGB"), spath, "JPEG")
            buf.close()

        # PIL image
        elif _is_pil_image(obj):
            _warn_of_other_pictures(obj, spath)
            write_picture(obj, spath, **_jpeg_options(obj))

        # matplotlib
        else:
            try:
                obj.savefig(buf, format="png")
            except:
                obj.figure.savefig(buf, format="png")

            buf.seek(0)
            img = Image.open(buf)
            write_picture(img.convert("RGB"), spath, "JPEG")
            buf.close()
        del obj

    # GIF
    elif ending.endswith(".gif"):
        # PIL image
        if _is_pil_image(obj):
            _write_gif(obj, spath)
        # plotly - convert via PNG first
        elif _is_plotly_figure(obj):
            buf = _io.BytesIO()
            obj.write_image(buf, format="png")
            buf.seek(0)
            img = Image.open(buf)
            write_picture(img, spath, "GIF")
            buf.close()
        # matplotlib
        else:
            buf = _io.BytesIO()
            try:
                obj.savefig(buf, format="png")
            except:
                obj.figure.savefig(buf, format="png")
            buf.seek(0)
            img = Image.open(buf)
            write_picture(img, spath, "GIF")
            buf.close()
        del obj

    # SVG
    elif ending.endswith(".svg"):
        # Plotly
        if _is_plotly_figure(obj):
            obj.write_image(file=spath, format="svg")
        # Matplotlib
        else:
            try:
                obj.savefig(spath, format="svg")
            except AttributeError:
                obj.figure.savefig(spath, format="svg")
        del obj

    # PDF
    elif ending.endswith(".pdf"):
        # Plotly
        if _is_plotly_figure(obj):
            obj.write_image(file=spath, format="pdf")
        # PIL Image - convert to PDF
        elif _is_pil_image(obj):
            # Convert RGBA to RGB if needed
            if obj.mode == "RGBA":
                rgb_img = Image.new("RGB", obj.size, (255, 255, 255))
                rgb_img.paste(obj, mask=obj.split()[3])
                write_picture(rgb_img, spath, "PDF")
            else:
                write_picture(obj, spath, "PDF")
        # Matplotlib
        else:
            try:
                obj.savefig(spath, format="pdf")
            except AttributeError:
                obj.figure.savefig(spath, format="pdf")
        del obj


# EOF
