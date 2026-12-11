"""Download the models the backend needs, once, while online.

Start-ASPIRE.ps1 runs the backend with HF_HUB_OFFLINE=1, so models must already be in the local
Hugging Face cache. Run this after pulling Phase 1/2 changes:
  .\\.venv\\Scripts\\python.exe download_models.py
"""
import os
os.environ.pop('HF_HUB_OFFLINE', None)
os.environ['HF_HUB_DISABLE_IMPLICIT_TOKEN'] = '1'   # public models; ignore any expired stored login token
from huggingface_hub import snapshot_download

MODELS = [
    os.getenv('EMBEDDING_MODEL', 'BAAI/bge-base-en-v1.5'),                    # embeddings + chunk tokenizer (~440 MB)
    os.getenv('RERANKER_MODEL', 'cross-encoder/ms-marco-MiniLM-L-6-v2'),       # reranker (~90 MB)
]
for m in dict.fromkeys(x for x in MODELS if x and '/' in x):
    path = snapshot_download(m, token=False, allow_patterns=['*.json', '*.txt', 'model.safetensors', '1_Pooling/*', 'tokenizer*', 'vocab*', 'special_tokens_map.json'])
    print('ready:', m, '->', path)
print('All models cached. The backend can now run offline.')
