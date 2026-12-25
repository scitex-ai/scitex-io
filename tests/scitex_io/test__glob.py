#!/usr/bin/env python3
# Timestamp: "2025-05-31"
# File: test__glob.py

"""Tests for the glob and parse_glob functions in scitex.io module."""

import contextlib
import os
import tempfile
from pathlib import Path
import pytest

# Required for scitex.io module
pytest.importorskip("h5py")
pytest.importorskip("zarr")


class TestPatternIsText:
    """A pattern names files; it means what is written in it."""

    def test_pattern_that_looks_like_code_finds_the_file_of_that_name(self, tmp_path):
        # Arrange
        from scitex_io import glob

        (tmp_path / "str(12)").touch()
        (tmp_path / "12").touch()
        # Act
        with contextlib.chdir(tmp_path):
            result = glob("str(12)")
        # Assert
        assert result == ["str(12)"]

    @pytest.mark.parametrize("quoted", ['f"{}"', "f'{}'", '"{}"', "rf'{}'", "{}"])
    def test_quoted_pattern_of_a_config_file_is_parsed(self, tmp_path, quoted):
        # Arrange
        from scitex_io import parse_glob

        (tmp_path / "sub_07").mkdir()
        (tmp_path / "sub_07" / "run_1.txt").touch()
        pattern = quoted.replace("{}", str(tmp_path / "sub_{id}" / "run_{run}.txt"))
        # Act
        result = parse_glob(pattern)
        # Assert
        assert result == (
            [str(tmp_path / "sub_07" / "run_1.txt")],
            [{"id": 7, "run": 1}],
        )


class TestGlobBasic:
    """Test basic glob functionality."""

    def test_glob_simple_pattern_len_result_is_3(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files
        (tmp_path / "file1.txt").touch()
        (tmp_path / "file2.txt").touch()
        (tmp_path / "file10.txt").touch()
        (tmp_path / "other.csv").touch()
        # Test glob
        pattern = str(tmp_path / "*.txt")
        # Act
        result = glob(pattern)
        # Act
        # Assert
        # Assert
        assert len(result) == 3

    def test_glob_simple_pattern_result_0_endswith_file1_txt(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files
        (tmp_path / "file1.txt").touch()
        (tmp_path / "file2.txt").touch()
        (tmp_path / "file10.txt").touch()
        (tmp_path / "other.csv").touch()
        # Test glob
        pattern = str(tmp_path / "*.txt")
        # Act
        result = glob(pattern)
        # Act
        # Assert
        # Assert
        assert result[0].endswith("file1.txt")

    def test_glob_simple_pattern_result_1_endswith_file2_txt(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files
        (tmp_path / "file1.txt").touch()
        (tmp_path / "file2.txt").touch()
        (tmp_path / "file10.txt").touch()
        (tmp_path / "other.csv").touch()
        # Test glob
        pattern = str(tmp_path / "*.txt")
        # Act
        result = glob(pattern)
        # Act
        # Assert
        # Assert
        assert result[1].endswith("file2.txt")

    def test_glob_simple_pattern_result_2_endswith_file10_txt(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files
        (tmp_path / "file1.txt").touch()
        (tmp_path / "file2.txt").touch()
        (tmp_path / "file10.txt").touch()
        (tmp_path / "other.csv").touch()
        # Test glob
        pattern = str(tmp_path / "*.txt")
        # Act
        result = glob(pattern)
        # Act
        # Assert
        # Assert
        assert result[2].endswith("file10.txt")  # Natural sort: 10 after 2


    def test_glob_natural_sorting(self, tmp_path):
        """Test that glob returns naturally sorted results."""
        # Arrange
        from scitex_io import glob

        # Create files with numbers
        for i in [1, 2, 10, 20, 100]:
            (tmp_path / f"data{i}.txt").touch()

        pattern = str(tmp_path / "data*.txt")
        result = glob(pattern)

        # Check natural sorting order
        # Act
        basenames = [os.path.basename(p) for p in result]
        # Assert
        assert basenames == [
            "data1.txt",
            "data2.txt",
            "data10.txt",
            "data20.txt",
            "data100.txt",
        ]

    def test_glob_no_matches(self, tmp_path):
        """Test glob with pattern that matches nothing."""
        # Arrange
        from scitex_io import glob

        pattern = str(tmp_path / "nonexistent*.txt")
        # Act
        result = glob(pattern)

        # Assert
        assert result == []

    def test_glob_recursive_pattern_len_result_is_2(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create nested structure
        (tmp_path / "dir1").mkdir()
        (tmp_path / "dir1" / "file1.txt").touch()
        (tmp_path / "dir2").mkdir()
        (tmp_path / "dir2" / "subdir").mkdir()
        (tmp_path / "dir2" / "subdir" / "file2.txt").touch()
        # Test recursive glob
        pattern = str(tmp_path / "**" / "*.txt")
        # Act
        result = glob(pattern)
        # Act
        # Assert
        # Assert
        assert len(result) == 2

    def test_glob_recursive_pattern_any_file1_txt_in_p_for_p_in_result(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create nested structure
        (tmp_path / "dir1").mkdir()
        (tmp_path / "dir1" / "file1.txt").touch()
        (tmp_path / "dir2").mkdir()
        (tmp_path / "dir2" / "subdir").mkdir()
        (tmp_path / "dir2" / "subdir" / "file2.txt").touch()
        # Test recursive glob
        pattern = str(tmp_path / "**" / "*.txt")
        # Act
        result = glob(pattern)
        # Act
        # Assert
        # Assert
        assert any("file1.txt" in p for p in result)

    def test_glob_recursive_pattern_any_file2_txt_in_p_for_p_in_result(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create nested structure
        (tmp_path / "dir1").mkdir()
        (tmp_path / "dir1" / "file1.txt").touch()
        (tmp_path / "dir2").mkdir()
        (tmp_path / "dir2" / "subdir").mkdir()
        (tmp_path / "dir2" / "subdir" / "file2.txt").touch()
        # Test recursive glob
        pattern = str(tmp_path / "**" / "*.txt")
        # Act
        result = glob(pattern)
        # Act
        # Assert
        # Assert
        assert any("file2.txt" in p for p in result)



class TestGlobParsing:
    """Test glob with parsing functionality."""

    def test_glob_with_parse_len_paths_is_3(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert len(paths) == 3

    def test_glob_with_parse_len_parsed_is_3(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert len(parsed) == 3

    def test_glob_with_parse_parsed_0_id_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[0]["id"] == 1

    def test_glob_with_parse_parsed_0_run_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[0]["run"] == 1

    def test_glob_with_parse_parsed_1_id_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[1]["id"] == 1

    def test_glob_with_parse_parsed_1_run_2(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[1]["run"] == 2

    def test_glob_with_parse_parsed_2_id_2(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[2]["id"] == 2

    def test_glob_with_parse_parsed_2_run_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create test files with pattern
        (tmp_path / "subj_001").mkdir()
        (tmp_path / "subj_001" / "run_01.txt").touch()
        (tmp_path / "subj_001" / "run_02.txt").touch()
        (tmp_path / "subj_002").mkdir()
        (tmp_path / "subj_002" / "run_01.txt").touch()
        # Test with parsing
        pattern = str(tmp_path / "subj_{id}" / "run_{run}.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[2]["run"] == 1


    def test_parse_glob_function_len_paths_is_3(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import parse_glob
        # Create test files
        (tmp_path / "exp_01_trial_001.dat").touch()
        (tmp_path / "exp_01_trial_002.dat").touch()
        (tmp_path / "exp_02_trial_001.dat").touch()
        # Test parse_glob
        pattern = str(tmp_path / "exp_{exp}_trial_{trial}.dat")
        # Act
        paths, parsed = parse_glob(pattern)
        # Act
        # Assert
        # Assert
        assert len(paths) == 3

    def test_parse_glob_function_len_parsed_is_3(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import parse_glob
        # Create test files
        (tmp_path / "exp_01_trial_001.dat").touch()
        (tmp_path / "exp_01_trial_002.dat").touch()
        (tmp_path / "exp_02_trial_001.dat").touch()
        # Test parse_glob
        pattern = str(tmp_path / "exp_{exp}_trial_{trial}.dat")
        # Act
        paths, parsed = parse_glob(pattern)
        # Act
        # Assert
        # Assert
        assert len(parsed) == 3

    def test_parse_glob_function_all_exp_in_p_and_trial_in_p_for_p_in_parsed(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import parse_glob
        # Create test files
        (tmp_path / "exp_01_trial_001.dat").touch()
        (tmp_path / "exp_01_trial_002.dat").touch()
        (tmp_path / "exp_02_trial_001.dat").touch()
        # Test parse_glob
        pattern = str(tmp_path / "exp_{exp}_trial_{trial}.dat")
        # Act
        paths, parsed = parse_glob(pattern)
        # Act
        # Assert
        # Assert
        assert all("exp" in p and "trial" in p for p in parsed)


    def test_glob_parse_complex_pattern_len_parsed_is_3(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create complex structure - use {year} placeholder for parsing
        base = tmp_path / "data" / "2024"
        base.mkdir(parents=True)
        (base / "patient_A01_session_pre_scan_001.nii").touch()
        (base / "patient_A01_session_post_scan_001.nii").touch()
        (base / "patient_B02_session_pre_scan_001.nii").touch()
        # Pattern with {year} so parsing can match the year directory
        pattern = str(
            tmp_path
            / "data"
            / "{year}"
            / "patient_{pid}_session_{session}_scan_{scan}.nii"
        )
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert len(parsed) == 3

    def test_glob_parse_complex_pattern_parsed_0_year_2024(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create complex structure - use {year} placeholder for parsing
        base = tmp_path / "data" / "2024"
        base.mkdir(parents=True)
        (base / "patient_A01_session_pre_scan_001.nii").touch()
        (base / "patient_A01_session_post_scan_001.nii").touch()
        (base / "patient_B02_session_pre_scan_001.nii").touch()
        # Pattern with {year} so parsing can match the year directory
        pattern = str(
            tmp_path
            / "data"
            / "{year}"
            / "patient_{pid}_session_{session}_scan_{scan}.nii"
        )
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[0]["year"] == 2024

    def test_glob_parse_complex_pattern_parsed_0_pid_a01(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create complex structure - use {year} placeholder for parsing
        base = tmp_path / "data" / "2024"
        base.mkdir(parents=True)
        (base / "patient_A01_session_pre_scan_001.nii").touch()
        (base / "patient_A01_session_post_scan_001.nii").touch()
        (base / "patient_B02_session_pre_scan_001.nii").touch()
        # Pattern with {year} so parsing can match the year directory
        pattern = str(
            tmp_path
            / "data"
            / "{year}"
            / "patient_{pid}_session_{session}_scan_{scan}.nii"
        )
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[0]["pid"] == "A01"

    def test_glob_parse_complex_pattern_parsed_0_session_post(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create complex structure - use {year} placeholder for parsing
        base = tmp_path / "data" / "2024"
        base.mkdir(parents=True)
        (base / "patient_A01_session_pre_scan_001.nii").touch()
        (base / "patient_A01_session_post_scan_001.nii").touch()
        (base / "patient_B02_session_pre_scan_001.nii").touch()
        # Pattern with {year} so parsing can match the year directory
        pattern = str(
            tmp_path
            / "data"
            / "{year}"
            / "patient_{pid}_session_{session}_scan_{scan}.nii"
        )
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[0]["session"] == "post"  # post < pre alphabetically

    def test_glob_parse_complex_pattern_parsed_0_scan_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create complex structure - use {year} placeholder for parsing
        base = tmp_path / "data" / "2024"
        base.mkdir(parents=True)
        (base / "patient_A01_session_pre_scan_001.nii").touch()
        (base / "patient_A01_session_post_scan_001.nii").touch()
        (base / "patient_B02_session_pre_scan_001.nii").touch()
        # Pattern with {year} so parsing can match the year directory
        pattern = str(
            tmp_path
            / "data"
            / "{year}"
            / "patient_{pid}_session_{session}_scan_{scan}.nii"
        )
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert parsed[0]["scan"] == 1



class TestGlobEnsureOne:
    """Test glob with ensure_one parameter."""

    def test_glob_ensure_one_success_len_result_is_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create exactly one matching file
        (tmp_path / "unique.txt").touch()
        pattern = str(tmp_path / "unique.txt")
        # Act
        result = glob(pattern, ensure_one=True)
        # Act
        # Assert
        # Assert
        assert len(result) == 1

    def test_glob_ensure_one_success_result_0_endswith_unique_txt(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create exactly one matching file
        (tmp_path / "unique.txt").touch()
        pattern = str(tmp_path / "unique.txt")
        # Act
        result = glob(pattern, ensure_one=True)
        # Act
        # Assert
        # Assert
        assert result[0].endswith("unique.txt")


    def test_glob_ensure_one_failure(self, tmp_path):
        """Test glob with ensure_one when multiple matches exist."""
        # Arrange
        from scitex_io import glob

        # Create multiple matching files
        (tmp_path / "file1.txt").touch()
        (tmp_path / "file2.txt").touch()

        # Act
        pattern = str(tmp_path / "*.txt")

        # Should raise AssertionError
        # Assert
        with pytest.raises(AssertionError):
            glob(pattern, ensure_one=True)

    def test_glob_ensure_one_no_match(self, tmp_path):
        """Test glob with ensure_one when no matches exist."""
        # Arrange
        from scitex_io import glob

        # Act
        pattern = str(tmp_path / "nonexistent.txt")

        # Should raise AssertionError
        # Assert
        with pytest.raises(AssertionError):
            glob(pattern, ensure_one=True)

    def test_parse_glob_ensure_one_len_paths_is_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import parse_glob
        # Create one file
        (tmp_path / "data_001.txt").touch()
        pattern = str(tmp_path / "data_{id}.txt")
        # Act
        paths, parsed = parse_glob(pattern, ensure_one=True)
        # Act
        # Assert
        # Assert
        assert len(paths) == 1

    def test_parse_glob_ensure_one_parsed_0_id_1(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import parse_glob
        # Create one file
        (tmp_path / "data_001.txt").touch()
        pattern = str(tmp_path / "data_{id}.txt")
        # Act
        paths, parsed = parse_glob(pattern, ensure_one=True)
        # Act
        # Assert
        # Assert
        assert parsed[0]["id"] == 1



class TestGlobAdvanced:
    """Test advanced glob scenarios."""

    def test_glob_curly_brace_pattern(self, tmp_path):
        """Test glob with curly brace expansion pattern."""
        # Arrange
        from scitex_io import glob

        # Create files in different directories
        for subdir in ["a", "b", "c"]:
            (tmp_path / subdir).mkdir()
            (tmp_path / subdir / "data.txt").touch()

        # Pattern with braces should be converted to wildcards
        pattern = str(tmp_path / "{a,b}" / "*.txt")
        # Act
        result = glob(pattern)

        # Should match files in all directories (braces become *)
        # Assert
        assert len(result) >= 2

    def test_glob_eval_safety(self, tmp_path):
        """Test that glob handles eval safely."""
        # Arrange
        from scitex_io import glob

        # Create a file
        (tmp_path / "test.txt").touch()

        # Pattern that might cause eval issues
        pattern = str(tmp_path / "test.txt'; import os; os.system('echo hacked')")

        # Should handle safely (fall back to regular glob)
        # Act
        result = glob(pattern)
        # Assert
        assert result == []  # No match for malicious pattern

    def test_glob_special_characters(self, tmp_path):
        """Test glob with special characters in filenames."""
        # Arrange
        from scitex_io import glob

        # Create files with special characters
        special_files = [
            "file with spaces.txt",
            "file-with-dashes.txt",
            "file_with_underscores.txt",
            "file.multiple.dots.txt",
        ]

        for fname in special_files:
            (tmp_path / fname).touch()

        pattern = str(tmp_path / "*.txt")
        # Act
        result = glob(pattern)

        # Assert
        assert len(result) == len(special_files)

    def test_glob_hidden_files(self, tmp_path):
        """Test glob with hidden files."""
        # Arrange
        from scitex_io import glob

        # Create hidden and regular files
        (tmp_path / ".hidden.txt").touch()
        (tmp_path / "visible.txt").touch()

        # Test with pattern that should match hidden files
        pattern = str(tmp_path / ".*")
        # Act
        result = glob(pattern)

        # Assert
        assert any(".hidden.txt" in p for p in result)


class TestGlobIntegration:
    """Test glob integration with other features."""

    def test_glob_with_pathlib(self, tmp_path):
        """Test glob works with pathlib paths."""
        # Arrange
        from scitex_io import glob

        # Create test structure
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        (data_dir / "file1.csv").touch()
        (data_dir / "file2.csv").touch()

        # Use pathlib Path for pattern
        pattern = data_dir / "*.csv"
        # Act
        result = glob(str(pattern))

        # Assert
        assert len(result) == 2

    def test_glob_parse_integration_len_parsed_is_6(self, tmp_path):
        # Arrange
        # Arrange
        from scitex_io import glob
        # Create structured data
        for year in [2022, 2023]:
            for month in [1, 2, 12]:
                dir_path = tmp_path / f"data_{year}_{month:02d}"
                dir_path.mkdir()
                (dir_path / "report.txt").touch()
        # Parse structured pattern
        pattern = str(tmp_path / "data_{year}_{month}" / "report.txt")
        # Act
        paths, parsed = glob(pattern, parse=True)
        # Act
        # Assert
        # Assert
        assert len(parsed) == 6

    def test_glob_parse_integration_2022_in_years(self, tmp_path):
        # Arrange
        from scitex_io import glob
        for year in [2022, 2023]:
            for month in [1, 2, 12]:
                dir_path = tmp_path / f"data_{year}_{month:02d}"
                dir_path.mkdir()
                (dir_path / "report.txt").touch()
        pattern = str(tmp_path / "data_{year}_{month}" / "report.txt")
        # Act
        _paths, parsed = glob(pattern, parse=True)
        years = [p["year"] for p in parsed]
        # Assert
        assert 2022 in years

    def test_glob_parse_integration_2023_in_years(self, tmp_path):
        # Arrange
        from scitex_io import glob
        for year in [2022, 2023]:
            for month in [1, 2, 12]:
                dir_path = tmp_path / f"data_{year}_{month:02d}"
                dir_path.mkdir()
                (dir_path / "report.txt").touch()
        pattern = str(tmp_path / "data_{year}_{month}" / "report.txt")
        # Act
        _paths, parsed = glob(pattern, parse=True)
        years = [p["year"] for p in parsed]
        # Assert
        assert 2023 in years


    def test_glob_empty_directory(self, tmp_path):
        """Test glob on empty directory."""
        # Arrange
        from scitex_io import glob

        # Empty directory
        pattern = str(tmp_path / "*")
        # Act
        result = glob(pattern)

        # Assert
        assert result == []


class TestGlobEdgeCases:
    """Test edge cases for glob function."""

    def test_glob_root_pattern(self):
        """Test glob with root directory pattern."""
        # Arrange
        from scitex_io import glob

        # Pattern at root - should work but return limited results
        # Act
        result = glob("/*.txt")

        # Should return list (possibly empty)
        # Assert
        assert isinstance(result, list)

    def test_glob_invalid_pattern(self, tmp_path):
        """Test glob with invalid pattern."""
        # Arrange
        from scitex_io import glob

        # Pattern with invalid syntax
        pattern = str(tmp_path / "[")

        # Should handle gracefully
        # Act
        result = glob(pattern)
        # Assert
        assert isinstance(result, list)

    def test_glob_unicode_filenames(self, tmp_path):
        """Test glob with unicode filenames."""
        # Arrange
        from scitex_io import glob

        # Create files with unicode names
        unicode_files = [
            "файл.txt",  # Russian
            "文件.txt",  # Chinese
            "ファイル.txt",  # Japanese
            "café.txt",  # French
        ]

        for fname in unicode_files:
            try:
                (tmp_path / fname).touch()
            except:
                pass  # Skip if filesystem doesn't support

        pattern = str(tmp_path / "*.txt")
        # Act
        result = glob(pattern)

        # Should handle unicode gracefully
        # Assert
        assert isinstance(result, list)


# --------------------------------------------------------------------------------

if __name__ == "__main__":
    import os

    import pytest

    pytest.main([os.path.abspath(__file__)])

# --------------------------------------------------------------------------------
# Start of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_glob.py
# --------------------------------------------------------------------------------
# #!/usr/bin/env python3
# # -*- coding: utf-8 -*-
# # Time-stamp: "2024-11-25 00:31:08 (ywatanabe)"
# # File: ./scitex_repo/src/scitex/io/_glob.py
#
# THIS_FILE = "/home/ywatanabe/proj/scitex_repo/src/scitex/io/_glob.py"
#
# import re as _re
# from glob import glob as _glob
# from pathlib import Path
# from typing import Union
# from scitex.str._parse import parse as _parse
# from natsort import natsorted as _natsorted
#
#
# def glob(expression: Union[str, Path], parse=False, ensure_one=False):
#     """
#     Perform a glob operation with natural sorting and extended pattern support.
#
#     This function extends the standard glob functionality by adding natural sorting
#     and support for curly brace expansion in the glob pattern.
#
#     Parameters:
#     -----------
#     expression : Union[str, Path]
#         The glob pattern to match against file paths. Can be a string or pathlib.Path object.
#         Supports standard glob syntax and curly brace expansion (e.g., 'dir/{a,b}/*.txt').
#     parse : bool, optional
#         Whether to parse the matched paths. Default is False.
#     ensure_one : bool, optional
#         Ensure exactly one match is found. Default is False.
#
#     Returns:
#     --------
#     Union[List[str], Tuple[List[str], List[dict]]]
#         If parse=False: A naturally sorted list of file paths
#         If parse=True: Tuple of (paths, parsed results)
#
#     Examples:
#     ---------
#     >>> glob('data/*.txt')
#     ['data/file1.txt', 'data/file2.txt', 'data/file10.txt']
#
#     >>> glob('data/{a,b}/*.txt')
#     ['data/a/file1.txt', 'data/a/file2.txt', 'data/b/file1.txt']
#
#     >>> paths, parsed = glob('data/subj_{id}/run_{run}.txt', parse=True)
#     >>> paths
#     ['data/subj_001/run_01.txt', 'data/subj_001/run_02.txt']
#     >>> parsed
#     [{'id': '001', 'run': '01'}, {'id': '001', 'run': '02'}]
#
#     >>> paths, parsed = glob('data/subj_{id}/run_{run}.txt', parse=True, ensure_one=True)
#     AssertionError  # if more than one file matches
#     """
#     # Convert Path objects to strings for consistency
#     if isinstance(expression, Path):
#         expression = str(expression)
#
#     glob_pattern = _re.sub(r"{[^}]*}", "*", expression)
#     # Enable recursive globbing for ** patterns
#     recursive = "**" in glob_pattern
#     try:
#         found_paths = _natsorted(_glob(eval(glob_pattern), recursive=recursive))
#     except:
#         found_paths = _natsorted(_glob(glob_pattern, recursive=recursive))
#
#     if ensure_one:
#         assert len(found_paths) == 1
#
#     if parse:
#         parsed = [_parse(found_path, expression) for found_path in found_paths]
#         return found_paths, parsed
#
#     else:
#         return found_paths
#
#
# def parse_glob(expression: Union[str, Path], ensure_one=False):
#     """
#     Convenience function for glob with parsing enabled.
#
#     Parameters:
#     -----------
#     expression : Union[str, Path]
#         The glob pattern to match against file paths. Can be a string or pathlib.Path object.
#     ensure_one : bool, optional
#         Ensure exactly one match is found. Default is False.
#
#     Returns:
#     --------
#     Tuple[List[str], List[dict]]
#         Matched paths and parsed results.
#
#     Examples:
#     ---------
#     >>> paths, parsed = pglob('data/subj_{id}/run_{run}.txt')
#     >>> paths
#     ['data/subj_001/run_01.txt', 'data/subj_001/run_02.txt']
#     >>> parsed
#     [{'id': '001', 'run': '01'}, {'id': '001', 'run': '02'}]
#
#     >>> paths, parsed = pglob('data/subj_{id}/run_{run}.txt', ensure_one=True)
#     AssertionError  # if more than one file matches
#     """
#     return glob(expression, parse=True, ensure_one=ensure_one)
#
#
# # EOF

# --------------------------------------------------------------------------------
# End of Source Code from: /home/ywatanabe/proj/scitex-code/src/scitex/io/_glob.py
# --------------------------------------------------------------------------------
