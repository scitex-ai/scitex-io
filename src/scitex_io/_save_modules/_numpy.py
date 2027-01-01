#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# Timestamp: "2025-05-16 12:19:07 (ywatanabe)"
# File: /data/gpfs/projects/punim2354/ywatanabe/scitex_repo/src/scitex/io/_save_modules/_numpy.py

import numpy as np

from ._lists import refuse_masked


def _save_npy(obj, spath):
    """
    Save a numpy array to .npy format.
    
    Parameters
    ----------
    obj : numpy.ndarray
        The numpy array to save.
    spath : str
        Path where the .npy file will be saved.
        
    Returns
    -------
    None
    """
    refuse_masked(obj, ".npy")
    if isinstance(obj, np.ma.MaskedArray):
        obj = obj.data  # nothing is masked; NumPy cannot write the masked type
    # Given a name, NumPy adds ".npy" to one that ends in ".NPY".
    with open(spath, "wb") as file:
        np.save(file, obj)


def _save_npz(obj, spath):
    """
    Save numpy arrays to .npz format.
    
    Parameters
    ----------
    obj : dict or list/tuple of numpy.ndarray
        Either a dictionary of arrays or a list/tuple of arrays.
    spath : str
        Path where the .npz file will be saved.
        
    Returns
    -------
    None
    
    Raises
    ------
    ValueError
        If obj is not a dict of arrays or a list/tuple of arrays.
    """
    if isinstance(obj, (list, tuple)) and all(isinstance(x, np.ndarray) for x in obj):
        obj = {str(ii): x for ii, x in enumerate(obj)}
    if not isinstance(obj, dict):
        raise ValueError(
            "For .npz files, obj must be a dict of arrays or a list/tuple of arrays."
        )
    for value in obj.values():
        refuse_masked(value, ".npz")
    # Given a name, NumPy adds ".npz" to one that ends in ".NPZ".
    with open(spath, "wb") as file:
        np.savez_compressed(file, **obj)
