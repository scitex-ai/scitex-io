#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# File: src/scitex_io/_load_modules/_markdown.py
"""Load Markdown files as text or HTML."""

import warnings

_STYLES = ("plain_text", "html", "html2text")
_EXTRA = "pip install 'scitex-io[markdown]'"


def _load_markdown(lpath_md, style="plain_text", **kwargs):
    """
    Load a Markdown file as plain text or HTML.

    Parameters
    ----------
    lpath_md : str
        The path to the Markdown file to be loaded.
    style : str, optional
        - ``"plain_text"`` (default): the text without link targets, laid out by
          html2text. Without html2text, the text of the file as it is written,
          with a warning.
        - ``"html2text"``: the same conversion, but an error without html2text.
          Use it if the result must be the same on every machine.
        - ``"html"``: HTML made by the ``markdown`` library.

    Returns
    -------
    str
        The content of the Markdown file in the requested style.

    Raises
    ------
    FileNotFoundError
        If the specified file does not exist.
    ValueError
        If an invalid style option is provided.
    ImportError
        If ``style="html2text"`` is requested without html2text.

    Notes
    -----
    html2text is not installed with scitex-io:
    ``pip install 'scitex-io[markdown]'``.
    """
    if style not in _STYLES:
        raise ValueError(
            "Invalid style option. Choose 'plain_text', 'html' or 'html2text'."
        )

    with open(lpath_md, "r") as file:
        markdown_content = file.read()

    if style != "html":
        try:
            import html2text
        except ModuleNotFoundError as error:
            if error.name != "html2text":
                raise
            if style == "html2text":
                raise ImportError(
                    f"Markdown style 'html2text' requires html2text: {_EXTRA}"
                ) from error
            warnings.warn(
                f"{lpath_md} is returned as it is written. To convert it to text "
                f"without link targets: {_EXTRA}",
                stacklevel=2,
            )
            return markdown_content

    import markdown

    html_content = markdown.markdown(markdown_content)
    if style == "html":
        return html_content

    text_maker = html2text.HTML2Text()
    text_maker.ignore_links = True
    text_maker.bypass_tables = False
    return text_maker.handle(html_content)


def load_markdown(lpath_md, style="plain_text"):
    """
    Load a Markdown file as plain text or HTML.

    Parameters
    ----------
    lpath_md : str
        The path to the Markdown file.
    style : str, optional
        ``"plain_text"`` (default), ``"html"`` or ``"html2text"``, which is
        ``"plain_text"`` with an error if html2text is not installed.

    Returns
    -------
    str
        The content of the Markdown file in the requested style.
    """
    return _load_markdown(lpath_md, style=style)


# EOF
