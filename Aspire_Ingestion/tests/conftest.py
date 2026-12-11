"""Resolve the project package and keep temporary test data on the project drive."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from aspire_ingestion.environment import configure_storage

configure_storage()
