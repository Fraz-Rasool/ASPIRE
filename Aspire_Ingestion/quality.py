"""Compatibility import for aspire_ingestion.quality."""
import sys
from aspire_ingestion import quality as implementation
sys.modules[__name__] = implementation
