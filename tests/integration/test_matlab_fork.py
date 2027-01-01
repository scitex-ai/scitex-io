"""Verify guarded MATLAB loads in a forked child."""

import multiprocessing

import pytest


def _load_logical_file(path):
    from scitex_io import load

    flag = load(path, mat_dtype=True)["flag"]
    assert (flag.tolist(), flag.dtype.kind) == ([[True, False]], "b")


@pytest.mark.skipif(
    "fork" not in multiprocessing.get_all_start_methods(), reason="requires fork"
)
def test_matlab_guarded_load_after_fork(tmp_path):
    # Arrange
    scipy_io = pytest.importorskip("scipy.io")
    from scitex_io._load_modules._matlab import _MATLAB_DTYPE_WARNING_LOCK

    path = tmp_path / "logical.mat"
    scipy_io.savemat(path, {"flag": [[True, False]]})
    context = multiprocessing.get_context("fork")
    child = context.Process(target=_load_logical_file, args=(path,))

    # Act
    try:
        with _MATLAB_DTYPE_WARNING_LOCK:
            child.start()
            child.join(timeout=5)
            exit_code = child.exitcode
    finally:
        if child.is_alive():
            child.kill()
            child.join(timeout=5)
        child.close()

    # Assert
    assert exit_code == 0, "guarded MATLAB load did not complete successfully in child"
