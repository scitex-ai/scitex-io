"""The composite figure's cache check reads the bundle it is given."""

from types import SimpleNamespace

from scitex_io.bundle.kinds._figure._composite import check_cache_valid


def test_a_bundle_without_an_exported_figure_has_no_valid_cache(tmp_path):
    # Arrange
    child = SimpleNamespace(path=tmp_path)
    # Act
    valid = check_cache_valid(child, "any")
    # Assert
    assert valid is False
