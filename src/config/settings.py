"""Project-wide paths and constants."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw" / "olist"          # extracted from data/raw/archive.zip
DATA_PROCESSED = ROOT / "data" / "processed"
FIGURES = ROOT / "reports" / "figures"
TABLES = ROOT / "reports" / "tables"

# Analysis window: full months with meaningful volume.
# 2016 has only ~330 orders (platform launch) and Sep–Oct 2018 only 20 (data cut-off).
WINDOW_START = "2017-01-01"
WINDOW_END = "2018-08-31 23:59:59"

# Delay buckets in days late versus the promised (estimated) date
DELAY_BINS = [-1000, 0, 3, 7, 1000]
DELAY_LABELS = ["On time / early", "1–3 days late", "4–7 days late", "8+ days late"]

# Two categories missing from the translation file (translated manually)
EXTRA_TRANSLATIONS = {
    "portateis_cozinha_e_preparadores_de_alimentos": "portable_kitchen_food_preparers",
    "pc_gamer": "pc_gamer",
}

# Seller priority list: minimum delivered single-seller orders for a stable late rate.
# Set from the data in notebook 03 (sellers with fewer orders have very noisy rates).
MIN_SELLER_ORDERS = 30
