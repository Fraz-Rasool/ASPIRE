"""Lazy local models, embeddings and Chroma collection access."""
from . import context as state
from .context import X, httpx, logging, os


def embedding_model():
 if state.PROVIDER!='local':raise RuntimeError('Local embedding model not used with provider '+state.PROVIDER)
 if state._model is None:
  from sentence_transformers import SentenceTransformer
  state._model=SentenceTransformer(state.MODEL)
 return state._model

state.embedding_model = embedding_model


def tokenizer():
 if state._tokenizer is None:
  if state.PROVIDER=='local' and state.MODEL==state.CHUNK_TOKENIZER:state._tokenizer=state.embedding_model().tokenizer
  else:
   from transformers import AutoTokenizer
   state._tokenizer=AutoTokenizer.from_pretrained(state.CHUNK_TOKENIZER)
 return state._tokenizer

state.tokenizer = tokenizer


def embedding_dimensions():return len(state.embed(['dimension probe'])[0])

state.embedding_dimensions = embedding_dimensions


def reranker():
 """Cross-encoder for reranking. Returns None if disabled or not downloaded (offline mode)."""
 if state._reranker is None and state.RERANKER:
  try:
   from sentence_transformers import CrossEncoder
   state._reranker=CrossEncoder(state.RERANKER)
  except Exception as e:
   logging.warning('Reranker unavailable (%s); falling back to hybrid ranking only',e);state._reranker=False
 return state._reranker or None

state.reranker = reranker


def chunks(text,size=state.CHUNK_TOKENS,overlap=state.OVERLAP_TOKENS):return X.chunk_text(text,state.tokenizer(),size,overlap)

state.chunks = chunks


def _openai_embed(texts):
 key=os.environ.get('OPENAI_API_KEY','')
 if not key:raise RuntimeError('EMBEDDING_PROVIDER=openai needs OPENAI_API_KEY in .env')
 out=[]
 for i in range(0,len(texts),96):
  r=httpx.post('https://api.openai.com/v1/embeddings',headers={'Authorization':'Bearer '+key},json={'model':state.MODEL,'input':texts[i:i+96]},timeout=120);r.raise_for_status()
  out.extend(d['embedding'] for d in sorted(r.json()['data'],key=lambda d:d['index']))
 return out

state._openai_embed = _openai_embed


def embed(texts):
 """Document embeddings (unit length)."""
 if state.PROVIDER=='openai':return state._openai_embed(texts)
 return state.embedding_model().encode(texts,normalize_embeddings=True,batch_size=16).tolist()

state.embed = embed


def embed_query(text):
 if state.PROVIDER=='openai':return state._openai_embed([text])
 return state.embedding_model().encode([state.QUERY_PREFIX+text],normalize_embeddings=True).tolist()

state.embed_query = embed_query


def client():
 if state._chroma is None:
  import chromadb
  state._chroma=chromadb.PersistentClient(path=str(state.STATE/'chroma'))
 return state._chroma

state.client = client


def collection():
 c=state.client().get_or_create_collection(state.COLLECTION,metadata={'embedding_model':state.MODEL,'pipeline_version':state.PIPELINE_VERSION,'hnsw:space':'cosine'})
 if c.metadata.get('embedding_model')!=state.MODEL:raise ValueError('Embedding model differs from existing collection; use a new state directory.')
 return c

state.collection = collection
