"""Create tables and load 26 fictional test vendors. Safe to re-run (skips if data exists)."""
from app import seed
seed(); print("Database ready.")
