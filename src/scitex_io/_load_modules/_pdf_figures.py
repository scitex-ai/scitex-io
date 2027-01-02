#!/usr/bin/env python3
"""Pair the figures of a PDF with their captions: ``load(path, mode="figures")``.

A wrong pair is worse than none. Figures and captions that stand next to each
other, with nothing between them, could belong together. They are paired only if
there is exactly one way to give each of them a partner; else the answer is
"unknown".
"""

import re
from collections import Counter, defaultdict
from itertools import combinations, pairwise
from string import ascii_uppercase
from typing import Any, Dict, List

from scitex_dev import try_import_optional

from ..pdf import match_caption

fitz = try_import_optional("fitz")

# Lengths are in points: 72 points are one inch.
_PANEL_GAP = 20  # panels of one figure are not farther apart
_MARGIN = 50  # running heads and page numbers stand in this band of a page
_LONG_TEXT = 40  # characters; shorter text can be an axis label or a panel letter
_DRAWING = (80, 36)  # smaller drawings are lines, frames and symbols


def _pair_figures(lpath: str) -> List[Dict[str, Any]]:
    """List the figures of a PDF with the caption of each.

    Parameters
    ----------
    lpath : str
        Path of the PDF file.

    Returns
    -------
    list of dict
        One for each picture, and for each drawing beside a caption:
        ``page`` (from 1), ``bbox`` (x0, y0, x1, y1 in points from the top left),
        ``kind`` ("picture" or "drawing"), ``caption`` (str or None) and ``result``:
        "paired", "no caption", or "unknown" if more than one answer is possible.
    """
    if fitz is None:
        raise ImportError(
            "PyMuPDF (fitz) required for figures and captions. Install with:\n"
            "  pip install PyMuPDF"
        )
    with fitz.open(lpath) as document:
        pages = [_read_page(page) for page in document]
    _leave_out_repeated(pages)
    groups, captions, edges = [], [], defaultdict(set)
    for page in pages:
        page["groups"] = _groups(page)
        groups += page["groups"]
        captions += page["captions"]
        for group in page["groups"]:
            for caption in page["captions"]:
                if _are_neighbours(group["bbox"], caption["bbox"], page):
                    _connect(edges, group, caption)
    for page, following in zip(pages, pages[1:]):
        _connect_across(edges, page, following)
    _solve(groups, captions, edges)
    return _answers(pages, edges)


# ---------------------------------------------------------------------------
# Reading a page
# ---------------------------------------------------------------------------
def _read_page(page) -> Dict[str, Any]:
    texts, tables, captions, doubtful = [], [], [], False
    for block in page.get_text("dict")["blocks"]:
        lines = [
            "".join(span["text"] for span in line["spans"]).strip()
            for line in block.get("lines", [])
        ]
        lines = [line for line in lines if line]
        if not lines:
            continue
        item = {"bbox": tuple(block["bbox"]), "text": " ".join(lines)}
        found = match_caption(lines[0])
        more_labels = any(match_caption(line) for line in lines[1:])
        doubtful |= more_labels
        if found and found["kind"].casefold() in {"table", "表"}:
            tables.append(item)
        elif found:
            label = "".join(found[0].split()).rstrip(".:|–—-").lower()
            label = label.replace("figure", "fig").replace("fig.", "fig")
            captions.append(
                {**item, "label": label, "partner": None, "ambiguous": more_labels}
            )
        else:
            texts.append(item)

    area = page.rect.width * page.rect.height
    figures = [
        {"kind": "picture", "bbox": tuple(image["bbox"])}
        for image in page.get_image_info()
    ]
    for rect in page.cluster_drawings():
        large = rect.width >= _DRAWING[0] and rect.height >= _DRAWING[1]
        if large and rect.width * rect.height < 0.85 * area:
            figures.append({"kind": "drawing", "bbox": tuple(rect)})
    for figure in figures:
        figure["page"] = page.number + 1
    return {
        "height": page.rect.height,
        "area": area,
        "texts": tables + [text for text in texts if len(text["text"]) >= _LONG_TEXT],
        "captions": captions,
        "doubtful": doubtful,
        "figures": figures,
        "repeated": [],
    }


def _leave_out_repeated(pages) -> None:
    """A small picture at the same place of three pages or more is a logo."""

    def place(figure):
        return tuple(round(value) for value in figure["bbox"])

    seen = Counter(place(f) for page in pages for f in page["figures"])
    for page in pages:
        for figure in list(page["figures"]):
            x0, y0, x1, y1 = figure["bbox"]
            small = (x1 - x0) * (y1 - y0) < 0.1 * page["area"]
            if small and seen[place(figure)] >= 3:
                page["figures"].remove(figure)
                page["repeated"].append(figure)


# ---------------------------------------------------------------------------
# Places
# ---------------------------------------------------------------------------
def _shared(a, b, axis) -> float:
    """Length that two boxes share along an axis (0: x, 1: y); below 0: the gap."""
    return min(a[axis + 2], b[axis + 2]) - max(a[axis], b[axis])


def _overlap(a, b, axis) -> bool:
    """Whether they share at least half of the shorter one."""
    shorter = min(a[axis + 2] - a[axis], b[axis + 2] - b[axis])
    return _shared(a, b, axis) >= shorter / 2 and _shared(a, b, axis) > 0


def _is_free(box, page, *ends) -> bool:
    """Whether no figure, caption or longer text stands in ``box``."""
    others = page["texts"] + page["captions"] + page["figures"]
    return not any(
        _shared(box, other["bbox"], 0) > 1 and _shared(box, other["bbox"], 1) > 1
        for other in others
        if not any(_contains(end, other["bbox"]) for end in ends)
    )


def _contains(box, other) -> bool:
    x, y = (other[0] + other[2]) / 2, (other[1] + other[3]) / 2
    return box[0] <= x <= box[2] and box[1] <= y <= box[3]


def _are_neighbours(a, b, page) -> bool:
    """One stands above the other, and nothing is between them."""
    if not _overlap(a, b, 0) or _contains(a, b) or _contains(b, a):
        return False
    upper, lower = sorted((a, b), key=lambda box: box[1])
    between = (max(a[0], b[0]), upper[3], min(a[2], b[2]), lower[1])
    return _is_free(between, page, a, b)


# ---------------------------------------------------------------------------
# Panels of one figure
# ---------------------------------------------------------------------------
def _groups(page) -> List[Dict[str, Any]]:
    """Join the pictures that are panels of one figure."""
    figures = page["figures"]
    for figure in figures:
        figure["near"] = {
            number
            for number, caption in enumerate(page["captions"])
            if _are_neighbours(figure["bbox"], caption["bbox"], page)
        }
        figure["lone"] = False
    _share_row_caption(figures, page["captions"])
    member = list(range(len(figures)))
    for a, b in combinations(range(len(figures)), 2):
        if not _is_close(figures[a]["bbox"], figures[b]["bbox"], page):
            continue
        if _are_panels(figures[a], figures[b]):
            old, new = member[b], member[a]
            member = [new if value == old else value for value in member]
        else:
            for figure in (figures[a], figures[b]):
                figure["lone"] |= not figure["near"]
    groups = []
    for number in sorted(set(member)):
        panels = [f for f, value in zip(figures, member) if value == number]
        boxes = list(zip(*(panel["bbox"] for panel in panels)))
        box = (min(boxes[0]), min(boxes[1]), max(boxes[2]), max(boxes[3]))
        groups.append({"bbox": box, "panels": panels, "partner": None})
    return groups


def _share_row_caption(figures, captions) -> None:
    """A short caption can name every panel of an aligned row."""
    rows = defaultdict(list)
    for figure in figures:
        _, top, _, bottom = figure["bbox"]
        rows[round(top), round(bottom)].append(figure)

    for row in rows.values():
        if len(row) < 2:
            continue
        row.sort(key=lambda figure: figure["bbox"][0])
        if any(
            not 0 <= right["bbox"][0] - left["bbox"][2] <= _PANEL_GAP
            for left, right in pairwise(row)
        ):
            continue
        which = set.union(*(figure["near"] for figure in row))
        if len(which) != 1:
            continue
        (number,) = which
        labels = re.findall(r"\(([A-Za-z])\)", captions[number]["text"])
        if (
            len(labels) == len(row)
            and "".join(labels).upper() == ascii_uppercase[: len(row)]
        ):
            for figure in row:
                figure["near"].add(number)


def _is_close(a, b, page) -> bool:
    if _shared(a, b, 0) > 0 and _shared(a, b, 1) > 0:
        return True
    for along, across in ((0, 1), (1, 0)):
        if _overlap(a, b, across) and -_PANEL_GAP <= _shared(a, b, along) <= 0:
            return across == 1 or _are_neighbours(a, b, page)
    return False


def _are_panels(a, b) -> bool:
    if _shared(a["bbox"], b["bbox"], 0) > 0:  # one above the other
        return not (a["near"] and b["near"]) or bool(a["near"] & b["near"])
    return a["near"] == b["near"] or bool(a["near"] & b["near"])


# ---------------------------------------------------------------------------
# Pairs
# ---------------------------------------------------------------------------
def _connect(edges, group, caption) -> None:
    edges[id(group)].add(id(caption))
    edges[id(caption)].add(id(group))


def _connect_across(edges, page, following) -> None:
    """The last thing on a page and the first one on the next can belong together."""
    for upper, lower in (("groups", "captions"), ("captions", "groups")):
        for a in page[upper]:
            for b in following[lower]:
                if _is_at_edge(a["bbox"], page, last=True) and _is_at_edge(
                    b["bbox"], following, last=False
                ):
                    group, caption = (a, b) if upper == "groups" else (b, a)
                    _connect(edges, group, caption)


def _is_at_edge(box, page, last) -> bool:
    bottom = page["height"] - _MARGIN
    if last:
        rest = (box[0], box[3], box[2], max(box[3], bottom))
    else:
        rest = (box[0], min(box[1], _MARGIN), box[2], box[1])
    return _is_free(rest, page, box)


def _solve(groups, captions, edges) -> None:
    """Pair what can be paired in exactly one way."""
    nodes = {id(node): node for node in groups + captions}
    labels = Counter(caption["label"] for caption in captions)
    left = set(edges)
    while left:
        part, todo = set(), [left.pop()]
        while todo:
            node = todo.pop()
            if node not in part:
                part.add(node)
                todo += edges[node]
        left -= part
        ways = _ways(part, edges) if len(part) <= 40 else []
        if len(ways) != 1:
            continue
        for a, b in ways[0]:
            group, caption = nodes[a], nodes[b]
            if "label" in group:
                group, caption = caption, group
            # The PDF reader can put two columns' captions in one text block.
            if labels[caption["label"]] == 1 and not caption["ambiguous"]:
                group["partner"], caption["partner"] = caption, group


def _ways(part, edges) -> List[list]:
    """At most two ways to give every node of ``part`` a partner of its own."""
    if not part:
        return [[]]
    node = min(part, key=lambda n: len(edges[n] & part))
    ways = []
    for other in edges[node] & part:
        for way in _ways(part - {node, other}, edges):
            ways.append([(node, other), *way])
            if len(ways) == 2:
                return ways
    return ways


def _figure_parts(group):
    """A picture enclosed by a paired drawing belongs to that drawing."""
    panels = group["panels"]
    if group["partner"] is None:
        return panels
    drawings = [panel["bbox"] for panel in panels if panel["kind"] == "drawing"]
    return [
        panel
        for panel in panels
        if panel["kind"] != "picture"
        or not any(
            left < panel["bbox"][0]
            and top < panel["bbox"][1]
            and right > panel["bbox"][2]
            and bottom > panel["bbox"][3]
            for left, top, right, bottom in drawings
        )
    ]


def _answers(pages, edges) -> List[Dict[str, Any]]:
    answers = []
    for page in pages:
        unclear = page["doubtful"] or any(
            caption["partner"] is None for caption in page["captions"]
        )
        found = [(figure, None, False) for figure in page["repeated"]]
        for group in page["groups"]:
            beside = bool(edges.get(id(group)))
            for figure in _figure_parts(group):
                if figure["kind"] == "picture" or beside:
                    doubt = beside or unclear or figure["lone"]
                    found.append((figure, group["partner"], doubt))
        for figure, caption, doubt in sorted(
            found, key=lambda item: (item[0]["bbox"][1], item[0]["bbox"][0])
        ):
            result = "paired" if caption else "unknown" if doubt else "no caption"
            answers.append(
                {
                    "page": figure["page"],
                    "bbox": figure["bbox"],
                    "kind": figure["kind"],
                    "caption": caption["text"] if caption else None,
                    "result": result,
                }
            )
    return answers


# EOF
