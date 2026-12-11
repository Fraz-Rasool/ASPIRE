"""Assemble the ingestion services and export the legacy app module interface."""
import sys
from . import context as state
from . import models

state.Base.metadata.create_all(state.engine)
from . import utilities, embeddings, registry, documents, processors, jobs
from . import retrieval, collection, monitoring

state.app = state.FastAPI(title='ASPIRE ingestion pilot', lifespan=state.lifespan)
from . import snapshots, routes

# One module object preserves assignments such as app.DATA in existing callers.
sys.modules[__name__] = state
