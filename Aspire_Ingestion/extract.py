"""Compatibility import for aspire_ingestion.extract."""
import sys
from aspire_ingestion import extract as implementation
sys.modules[__name__] = implementation
