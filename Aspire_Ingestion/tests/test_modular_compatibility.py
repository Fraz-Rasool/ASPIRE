"""Regression checks for compatibility imports and modular snapshot exports."""
import hashlib
import json
import os
import tempfile
from pathlib import Path

os.environ['STATE_ROOT'] = tempfile.mkdtemp(prefix='aspire-modular-')
os.environ['DATABASE_URL'] = 'sqlite:///' + (Path(os.environ['STATE_ROOT']) / 'test.db').as_posix()
os.environ['ASPIRE_API_KEY'] = 'unit-test-key'

import app
import extract
import quality
from aspire_ingestion import extract as packaged_extract
from aspire_ingestion import quality as packaged_quality


def test_legacy_imports_share_the_same_module():
    assert extract is packaged_extract
    assert quality is packaged_quality
    assert app.search.__module__ == 'aspire_ingestion.retrieval'
    assert app.work_once.__module__ == 'aspire_ingestion.jobs'
    assert app.HOME == Path(__file__).resolve().parents[1]


def test_new_snapshot_captures_the_complete_package(monkeypatch):
    class EmptyCollection:
        def get(self, **kwargs):
            return {'ids': [], 'documents': [], 'metadatas': [], 'embeddings': []}

    monkeypatch.setattr(app, 'collection', lambda: EmptyCollection())
    monkeypatch.setattr(app, 'embedding_dimensions', lambda: 768)
    manifest = app.snapshot('modular-regression')
    snapshot = app.STATE / 'snapshots' / 'modular-regression'
    assert 'aspire_ingestion/retrieval.py' in {p.replace('\\', '/') for p in manifest['files']}
    for relative, expected in manifest['files'].items():
        assert hashlib.sha256((snapshot / relative).read_bytes()).hexdigest() == expected
    stored = json.loads((snapshot / 'manifest.json').read_text())
    assert stored['implementation_package_sha256'] == manifest['implementation_package_sha256']
    assert (snapshot / 'aspire_ingestion/environment.py').exists()


def test_python_caches_and_temporary_files_are_on_project_drive():
    workspace = app.HOME.parent
    for setting in ('TMP', 'TEMP', 'TMPDIR', 'HF_HOME', 'PIP_CACHE_DIR', 'XDG_CACHE_HOME', 'TORCH_HOME'):
        assert Path(os.environ[setting]).is_relative_to(workspace)
    assert Path(tempfile.gettempdir()).is_relative_to(workspace)
