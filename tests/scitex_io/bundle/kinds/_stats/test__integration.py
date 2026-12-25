#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Results of real tests, saved as a bundle and loaded, keep every number.

scitex-stats is optional; without it these tests are skipped.
"""

import subprocess
import sys

import pytest

st = pytest.importorskip("scitex_stats", minversion="1.7.0")

A = [4.1, 5.0, 3.8, 4.6, 5.3, 4.4, 4.9, 4.0]
B = [5.9, 5.1, 6.4, 5.5, 6.8, 6.0, 5.2, 6.1]
C = [4.7, 5.6, 5.0, 6.2, 5.4, 4.8, 5.8, 5.3]


def _pairs(results):
    """The three pairs of an ANOVA with a t-test each, corrected after Holm."""
    names = ("A vs B", "A vs C", "B vs C")
    return [{"name": n, **r} for n, r in zip(names, st.correct.correct_holm(results))]


def _pairs_of_posthoc(method):
    """The pairs of a post-hoc test, with the corrected p-values of that test."""
    return st.posthoc.posthoc_test([A, B, C], method=method)["comparisons"]


RESULTS = {
    "t-test": lambda: [st.test_ttest_ind(A, B)],
    "Mann-Whitney": lambda: [st.test_mannwhitneyu(A, C)],
    "Pearson": lambda: [st.test_pearson(A, B)],
    "ANOVA with corrected pairs": lambda: [
        st.test_anova([A, B, C]),
        *_pairs(
            [st.test_ttest_ind(A, B), st.test_ttest_ind(A, C), st.test_ttest_ind(B, C)]
        ),
    ],
    "Tukey": lambda: _pairs_of_posthoc("tukey"),
    "Dunnett": lambda: _pairs_of_posthoc("dunnett"),
    "no statistic": lambda: [{"name": "x", "method": "permutation", "p_value": 0.02}],
    "no p-value": lambda: [{"name": "x", "method": "t-test", "statistic": 2.5}],
    "unknown names": lambda: [{"name": "x", "method": "t-test", "P": 0.01, "T": 3.1}],
}


def _given(result):
    """The numbers of a result, by the names scitex-stats uses; absent ones ``None``."""
    p = result.get("p_value", result.get("pvalue"))
    adjusted = result.get("pvalue_adjusted")
    shown = p if adjusted is None else adjusted
    return {
        # a pair of a post-hoc test has its own name for it; Tukey's pair has none
        "statistic": result.get("statistic", result.get("t_statistic")),
        "df": result.get("df"),
        "p_value": p,
        "pvalue_adjusted": adjusted,
        "significant": None if shown is None else shown < 0.05,
        "effect_size": result.get("effect_size"),
    }


def _held(stats):
    """The same numbers, as a ``Stats`` holds them."""
    return [
        {
            "statistic": r.statistic,
            "df": r.df,
            "p_value": r.p_value,
            "pvalue_adjusted": r.pvalue_adjusted,
            "significant": r.significant,
            "effect_size": r.effect_size and r.effect_size.value,
        }
        for r in (a.results for a in stats.analyses)
    ]


@pytest.mark.parametrize("case", RESULTS)
def test_conversion_holds_every_number_of_the_test(case):
    # Arrange
    from scitex_io.bundle.kinds._stats import test_result_to_stats

    result = RESULTS[case]()[-1]
    # Act
    stats = test_result_to_stats(result)
    # Assert
    assert _held(stats) == [_given(result)]


@pytest.mark.parametrize("as_zip", [False, True], ids=["folder", "zip"])
@pytest.mark.parametrize("case", RESULTS)
def test_saved_bundle_holds_every_number_of_the_test(tmp_path, case, as_zip):
    # Arrange
    from scitex_io.bundle import Bundle
    from scitex_io.bundle.kinds._stats import save_stats

    results = RESULTS[case]()
    # Act
    path = save_stats(results, tmp_path / "result", as_zip=as_zip)
    # Assert
    assert _held(Bundle(path).stats) == [_given(r) for r in results]


@pytest.mark.parametrize("case", RESULTS)
def test_load_stats_returns_every_number_it_names(tmp_path, case):
    # Arrange
    from scitex_io.bundle.kinds._stats import load_stats, save_stats

    names = ("p_value", "pvalue_adjusted", "significant", "effect_size")
    results = RESULTS[case]()
    path = save_stats(results, tmp_path / "result")
    # Act
    loaded = load_stats(path)["comparisons"]
    # Assert
    assert [[row[n] for n in names] for row in loaded] == [
        [_given(r)[n] for n in names] for r in results
    ]


def test_correction_that_changes_the_verdict_is_kept(tmp_path):
    # Arrange: significant alone, not significant after the correction
    from scitex_io.bundle.kinds._stats import load_stats, save_stats

    rows = [{"pvalue": p, "test_method": "t"} for p in (0.03, 0.04, 0.5)]
    path = save_stats(st.correct.correct_holm(rows), tmp_path / "result")
    # Act
    first = load_stats(path)["comparisons"][0]
    # Assert
    assert (first["p_value"], first["significant"], first["formatted"]) == (
        0.03,
        False,
        "ns",
    )


def test_result_of_the_caller_is_not_changed():
    # Arrange
    from scitex_io.bundle.kinds._stats import test_result_to_stats

    result = {"name": "x", "method": "t-test", "p_value": 0.01, "inputs": {"n": 8}}
    # Act
    test_result_to_stats(result)
    # Assert
    assert result["inputs"] == {"n": 8}


# payload/stats.json as scitex-io 0.14.0 wrote it for a t-test with t = -3.97 and
# p = 0.007 (test_ttest_ind([1, 2, 3, 4], [5, 6, 7, 9]) of scitex-stats).
OF_0_14_0 = """{
  "analyses": [
    {
      "result_id": "2f4d48b4-c6e7-46ed-b8c4-a46bfb76fe98",
      "method": {
        "name": "unknown"
      },
      "results": {
        "statistic": 0.0,
        "statistic_name": "",
        "p_value": 1.0
      },
      "inputs": {
        "comparison_name": "analysis"
      }
    }
  ]
}"""


def test_loading_an_old_bundle_with_made_up_numbers_warns(tmp_path):
    # Arrange
    from scitex_io.bundle.kinds._stats import load_stats, save_stats

    path = save_stats([st.test_ttest_ind(A, B)], tmp_path / "old")
    (path / "payload" / "stats.json").write_text(OF_0_14_0)
    # Act
    load = load_stats
    # Assert
    with pytest.warns(UserWarning, match="Do not use these numbers"):
        load(path)


@pytest.mark.parametrize("first", ["scitex_io.bundle", "scitex_stats._bundle_io"])
def test_either_package_may_be_imported_first(tmp_path, first):
    # Arrange: each of the two imports the other
    code = (
        f"import {first}\n"
        "from scitex_io.bundle.kinds._stats import load_stats, save_stats\n"
        f"p = save_stats([{{'method': 't', 'p_value': 0.01}}], {str(tmp_path / 'r')!r})\n"
        "print(load_stats(p)['comparisons'][0]['p_value'])\n"
    )
    # Act
    run = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    # Assert
    assert run.stdout.strip() == "0.01", run.stderr


def test_integration_module_imports():
    # Arrange
    module_path = "scitex_io.bundle.kinds._stats._integration"
    # Act
    from scitex_io.bundle.kinds._stats import _integration

    # Assert
    assert _integration.__name__ == module_path


def test_public_symbols_reexported_from_kind_package():
    # Arrange
    import scitex_io.bundle.kinds._stats as kind_pkg

    # Act
    syms = [
        getattr(kind_pkg, "test_result_to_stats", None),
        getattr(kind_pkg, "save_stats", None),
        getattr(kind_pkg, "load_stats", None),
        getattr(kind_pkg, "BUNDLE_AVAILABLE", None),
    ]
    # Assert
    assert all(callable(s) for s in syms[:3]) and syms[3] is True


def test_flat_dict_round_trips_through_stats_schema():
    # Arrange
    from scitex_io.bundle.kinds._stats._integration import test_result_to_stats

    flat = {
        "name": "Control vs Treatment",
        "method": "t-test",
        "p_value": 0.003,
        "statistic": 2.5,
        "statistic_name": "t",
        "effect_size": 1.21,
        "ci95": [0.5, 1.8],
    }

    # Act
    stats = test_result_to_stats(flat)

    # Assert
    assert (
        len(stats.analyses) == 1
        and stats.analyses[0].method.name == "t-test"
        and stats.analyses[0].results.p_value == 0.003
        and stats.analyses[0].results.effect_size.value == 1.21
    )


# EOF
