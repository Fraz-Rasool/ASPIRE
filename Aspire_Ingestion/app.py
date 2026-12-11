"""Compatible ASGI entry point. Start with uvicorn app:app."""
import sys
from aspire_ingestion import runtime as implementation
sys.modules[__name__] = implementation
