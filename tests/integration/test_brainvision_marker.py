"""Load a generated BrainVision recording through the public API."""

from functools import partial
from struct import pack

import pytest

from scitex_io import load


@pytest.fixture
def brainvision_recording(tmp_path):
    pytest.importorskip("mne")
    (tmp_path / "synthetic.eeg").write_bytes(pack("<4h", 1, 2, 3, 4))
    (tmp_path / "synthetic.vhdr").write_text(
        "Brain Vision Data Exchange Header File Version 1.0\n"
        "[Common Infos]\nDataFile=synthetic.eeg\nMarkerFile=synthetic.vmrk\n"
        "DataFormat=BINARY\nDataOrientation=MULTIPLEXED\n"
        "NumberOfChannels=1\nSamplingInterval=10000\n"
        "[Binary Infos]\nBinaryFormat=INT_16\n[Channel Infos]\nCh1=synthetic,,1,uV\n",
        encoding="ascii",
    )
    (tmp_path / "synthetic.vmrk").write_text(
        "Brain Vision Data Exchange Marker File, Version 1.0\n"
        "[Common Infos]\nDataFile=synthetic.eeg\n"
        "[Marker Infos]\nMk1=Stimulus,S  1,2,1,0\n",
        encoding="ascii",
    )
    return tmp_path


@pytest.mark.parametrize("suffix", ["vmrk", "vhdr", "eeg"])
def test_brainvision_entry_points_load_samples_and_markers(
    brainvision_recording, suffix
):
    # Arrange
    path = brainvision_recording / f"synthetic.{suffix}"

    # Act
    raw = load(path, verbose=False)
    samples = raw.get_data()
    result = (
        raw.ch_names,
        raw.info["sfreq"],
        samples.shape,
        samples[0].tolist(),
        raw.annotations.description.tolist(),
    )

    # Assert
    assert result == (
        ["synthetic"],
        100.0,
        (1, 4),
        pytest.approx([1e-6, 2e-6, 3e-6, 4e-6]),
        ["Stimulus/S  1"],
    )


def test_brainvision_marker_names_missing_header(tmp_path):
    # Arrange
    pytest.importorskip("mne")
    path = tmp_path / "missing.vmrk"
    path.write_text(
        "Brain Vision Data Exchange Marker File, Version 1.0\n", encoding="ascii"
    )

    # Act
    load_marker = partial(load, path, verbose=False)

    # Assert
    with pytest.raises(ValueError, match=r"missing\.vhdr"):
        load_marker()
