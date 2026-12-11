"""Compatibility import for aspire_ingestion.api_adapters."""
import sys
from aspire_ingestion import api_adapters as implementation
sys.modules[__name__] = implementation
