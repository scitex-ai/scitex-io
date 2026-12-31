#!/usr/bin/env python3
"""Project configuration management with load_configs.

Demonstrates how to centralize hard-coded parameters (magic numbers)
in YAML files under a config/ directory, loaded as a single DotDict
with dot-notation access.

Convention: use UPPER_CASE for config keys to signal user-defined constants.

Usage:
    python -m pip install scitex  # for @stx.session
    python 03_load_configs.py
"""

from pathlib import Path

import scitex as stx
from scitex_io import load_configs, save

CONFIG_DIR = Path(__file__).resolve().parent / "config-examples"


@stx.session
def main(CONFIG=stx.session.INJECTED, logger=stx.session.INJECTED):
    # Load all configs at once — namespaced by filename
    CONFIG = load_configs(config_dir=CONFIG_DIR, IS_DEBUG=False)

    print("=== Production Config ===")
    print(f"CONFIG.PATHS.DATA_DIR        = {CONFIG.PATHS.DATA_DIR}")
    print(f"CONFIG.PREPROCESS.SAMPLE_RATE = {CONFIG.PREPROCESS.SAMPLE_RATE}")
    print(
        "CONFIG.PREPROCESS.BANDPASS_LOW, BANDPASS_HIGH = "
        f"{CONFIG.PREPROCESS.BANDPASS_LOW}, {CONFIG.PREPROCESS.BANDPASS_HIGH}"
    )
    print(f"CONFIG.MODEL.ENCODER.HIDDEN_DIM = {CONFIG.MODEL.ENCODER.HIDDEN_DIM}")
    print(f"CONFIG.MODEL.BATCH_SIZE      = {CONFIG.MODEL.BATCH_SIZE}")

    # Debug mode — DEBUG_ prefixed values override their counterparts
    CONFIG_DBG = load_configs(config_dir=CONFIG_DIR, IS_DEBUG=True)

    print("\n=== Debug Config (IS_DEBUG=True) ===")
    print(f"CONFIG.PREPROCESS.SAMPLE_RATE = {CONFIG_DBG.PREPROCESS.SAMPLE_RATE}")
    print(f"CONFIG.PREPROCESS.N_CHANNELS  = {CONFIG_DBG.PREPROCESS.N_CHANNELS}")
    print(f"CONFIG.MODEL.BATCH_SIZE      = {CONFIG_DBG.MODEL.BATCH_SIZE}")

    # DotDict is also a regular dict
    print(f"\nNamespaces: {list(CONFIG.keys())}")
    print(f"Model keys: {list(CONFIG.MODEL.keys())}")

    # Export merged config as JSON for reproducibility
    output_dir = CONFIG_DIR.parent / "03_load_configs_out"
    path = save(CONFIG.to_dict(), output_dir / "merged_config.json", verbose=False)
    print(f"\nMerged config saved to: {path}")
    return 0


if __name__ == "__main__":
    main()
