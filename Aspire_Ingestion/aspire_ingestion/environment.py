"""Keep project caches and temporary work beside the ingestion workspace."""
import os
import tempfile
from pathlib import Path


def configure_storage():
    workspace = Path(__file__).resolve().parents[2]
    development = workspace / '_dev'
    temporary = development / 'scratch' / 'tmp'
    temporary.mkdir(parents=True, exist_ok=True)
    locations = {
        'TMP': temporary,
        'TEMP': temporary,
        'TMPDIR': temporary,
        'HF_HOME': development / 'hf',
        'PIP_CACHE_DIR': development / 'pipcache',
        'XDG_CACHE_HOME': development / 'cache',
        'TORCH_HOME': development / 'cache' / 'torch',
    }
    for name, path in locations.items():
        os.environ[name] = str(path)
    tempfile.tempdir = str(temporary)
