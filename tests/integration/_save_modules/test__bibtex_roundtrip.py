"""load -> save -> load keeps BibTeX field values byte-identical.

Fixtures are shaped like what researchers actually paste into a .bib file:
an arXiv "Export BibTeX citation", a Crossref content-negotiation record and
a journal-site export. Each carries the TeX that a lossy loader or saver
corrupts: accents, `--` page ranges, `~` ties, `\\&`, inline math, and URLs
with `%` and `_`.
"""

from __future__ import annotations

import pytest

import scitex_io

ARXIV = r"""@misc{vaswani2017attention,
      title={Attention Is All You Need},
      author={Ashish Vaswani and Noam Shazeer and Niki Parmar and Jakob Uszkoreit and Llion Jones and Aidan N. Gomez and {\L}ukasz Kaiser and Illia Polosukhin},
      year={2017},
      eprint={1706.03762},
      archivePrefix={arXiv},
      primaryClass={cs.CL},
      url={https://arxiv.org/abs/1706.03762},
}
"""

CROSSREF = r"""@article{Garcia_2021,
  title={Bounds for $\ell_p$-regularised estimators in $O(n \log n)$ time},
  volume={12},
  ISSN={2041-1723},
  url={http://dx.doi.org/10.1038/s41467-021-23456-7},
  DOI={10.1038/s41467-021-23456-7},
  number={1},
  journal={Nature Communications},
  publisher={Springer Science and Business Media LLC},
  author={Garc{\'\i}a, Mar{\'\i}a and M{\"u}ller, J{\"o}rg and O'Brien, Se{\'a}n},
  year={2021},
  pages={1--10}
}
"""

JOURNAL = r"""@article{Smith2019,
  author = {Smith, John~R. and Nguy{\~{\^e}}n, Van~A.},
  title = {{DNA} Repair \& Replication: The {R}ole of {\em p53} in 50\% of Tumours},
  journal = {J.~Mol.~Biol.},
  volume = {431},
  number = {7},
  pages = {1234--1250},
  year = {2019},
  note = {Erratum in vol.~432, pp.~5--6},
  url = {https://example.org/papers/smith_2019%20final.pdf?id=a_b&v=2},
  doi = {10.1016/j.jmb.2019.01.001},
}
"""

FIXTURES = {"arxiv": ARXIV, "crossref": CROSSREF, "journal": JOURNAL}


def _round_trip(tmp_path, name):
    source = tmp_path / f"{name}.bib"
    source.write_text(FIXTURES[name], encoding="utf-8")
    loaded = scitex_io.load(str(source))
    out = tmp_path / f"{name}_saved.bib"
    scitex_io.save(loaded, str(out), add_header=False)
    return loaded, scitex_io.load(str(out)), out


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_fields_survive_load_save_load_byte_identical(tmp_path, name):
    # Arrange
    fixture = name
    # Act
    loaded, reloaded, _ = _round_trip(tmp_path, fixture)
    # Assert
    assert [e["fields"] for e in reloaded] == [e["fields"] for e in loaded]


@pytest.mark.parametrize(
    ("name", "field", "expected"),
    [
        ("crossref", "pages", "1--10"),
        ("journal", "pages", "1234--1250"),
        ("journal", "journal", "J.~Mol.~Biol."),
        ("journal", "note", "Erratum in vol.~432, pp.~5--6"),
        (
            "journal",
            "title",
            r"{DNA} Repair \& Replication: The {R}ole of {\em p53} in 50\% of Tumours",
        ),
        ("journal", "author", r"Smith, John~R. and Nguy{\~{\^e}}n, Van~A."),
        (
            "journal",
            "url",
            "https://example.org/papers/smith_2019%20final.pdf?id=a_b&v=2",
        ),
        (
            "crossref",
            "title",
            r"Bounds for $\ell_p$-regularised estimators in $O(n \log n)$ time",
        ),
        (
            "crossref",
            "author",
            r"Garc{\'\i}a, Mar{\'\i}a and M{\"u}ller, J{\"o}rg and O'Brien, Se{\'a}n",
        ),
        ("arxiv", "url", "https://arxiv.org/abs/1706.03762"),
    ],
)
def test_loader_returns_tex_source_verbatim(tmp_path, name, field, expected):
    # Arrange
    source = tmp_path / f"{name}.bib"
    source.write_text(FIXTURES[name], encoding="utf-8")
    # Act
    fields = scitex_io.load(str(source))[0]["fields"]
    # Assert
    assert fields[field] == expected


def test_saved_file_keeps_page_range_double_hyphen(tmp_path):
    # Arrange
    fixture = "crossref"
    # Act
    _, _, out = _round_trip(tmp_path, fixture)
    # Assert
    assert "pages = {1--10}" in out.read_text(encoding="utf-8")


def test_saver_escapes_a_bare_ampersand_in_plain_text(tmp_path):
    # Arrange
    out = tmp_path / "plain.bib"
    entry = {"entry_type": "misc", "key": "k", "fields": {"title": "Salt & Pepper"}}
    # Act
    scitex_io.save(entry, str(out), add_header=False)
    # Assert
    assert scitex_io.load(str(out))[0]["fields"]["title"] == r"Salt \& Pepper"


# EOF
