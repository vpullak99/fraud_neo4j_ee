from pathlib import Path
PROJECT_ROOT = '/Users/varun/Projects/ied_deriv_strats'

DATA_DIR = PROJECT_ROOT + '/data/'

DUCK_DIR = DATA_DIR + 'duckdb/'

DATA_PROVIDER = "yfinance"

def ensure_data_dirs() -> None:
    """
    Ensure required data directories exist.
    Safe to call multiple times.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    DUCK_DIR.mkdir(parents=True, exist_ok=True)