"""Process configuration, shared model state and compatibility exports.

Service modules hold the implementation. This module preserves the original app API
and its mutable settings for scripts and integrations that import app.
"""
import os, json, hashlib, re, math, threading, shutil, uuid, logging, io
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode
from contextlib import asynccontextmanager
import httpx, pandas as pd
from sqlalchemy import create_engine, Column, String, Text, JSON, Float, select
from sqlalchemy.orm import DeclarativeBase, Session
from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel, Field
import base64
from . import quality as Q, extract as X, api_adapters as A


HOME = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv('DATA_ROOT', str(HOME.parent / 'Aspire Dataset'))).resolve()
STATE = Path(os.getenv('STATE_ROOT', str(HOME / 'runtime'))).resolve()
REGISTRY = HOME / 'registry' / 'ASPIRE_Dataset1_Source_Inventory.xlsx'
PROVIDER = os.getenv('EMBEDDING_PROVIDER', 'local')
MODEL = os.getenv('EMBEDDING_MODEL', 'BAAI/bge-base-en-v1.5' if PROVIDER == 'local' else 'text-embedding-3-small')
CHUNK_TOKENIZER = os.getenv('CHUNK_TOKENIZER', 'BAAI/bge-base-en-v1.5')
QUERY_PREFIX = os.getenv('EMBEDDING_QUERY_PREFIX', 'Represent this sentence for searching relevant passages: ' if 'bge-' in MODEL and 'm3' not in MODEL else '')
RERANKER = os.getenv('RERANKER_MODEL', 'cross-encoder/ms-marco-MiniLM-L-6-v2')
PIPELINE_VERSION = 'chunk450-v4'
COLLECTION = 'aspire_' + PIPELINE_VERSION + ('' if PROVIDER == 'local' else '_' + PROVIDER)
CHUNK_TOKENS, OVERLAP_TOKENS = (int(os.getenv('CHUNK_TOKENS', '450')), int(os.getenv('OVERLAP_TOKENS', '60')))
GATE = {k: float(os.getenv('GATE_' + k.upper(), v)) for k, v in {'alone': '0.65', 'trade_alone': '0.48', 'trade_keywords': '0.45', 'trade_strong': '0.40', 'search_keywords': '0.50', 'cross_keywords': '0.54', 'cross_strong': '0.50'}.items()}
RERANK_MIN = float(os.getenv('RERANK_MIN', '0.004'))
DB = os.getenv('DATABASE_URL', 'sqlite:///' + str(STATE / 'aspire.db').replace('\\', '/'))
engine = create_engine(DB, **{'connect_args': {'check_same_thread': False}} if DB.startswith('sqlite') else {})
gate = threading.RLock()
stop = threading.Event()
_model = None
_chroma = None
_reranker = None
_prototypes = None
_tokenizer = None
MAX_FEED_ITEMS = int(os.getenv('MAX_FEED_ITEMS', '100'))
MAX_ITEMS_DEFAULT = {'LIVE_API': int(os.getenv('MAX_ITEMS_API', '25')), 'LIVE_RSS': int(os.getenv('MAX_ITEMS_RSS', '40'))}
BULK_MAX_BYTES = int(os.getenv('BULK_MAX_BYTES', str(3000000000)))
BULK_RE = re.compile('\\.(gz|zip|7z|tar|csv|tsv|xlsx?|json)(\\?|$)')
MAX_REMOTE_BYTES = int(os.getenv('MAX_REMOTE_BYTES', str(40000000)))
TEXT_EXT = {'.md', '.txt'}
PROFILE_ROWS = int(os.getenv('PROFILE_ROWS', '200000'))
PBS_TOLERANCE = float(os.getenv('PBS_TOLERANCE', '0.06'))
UNIT_RE = re.compile('((?:\\d+(?:\\.\\d+)?\\s*)?(?:kg|ltr|litre|liter|gm|grams?|each|dozen|mtr|meter|pack|bottle|tin|cake|pair|per plate|per cup|per unit|mmbtu|per min\\w*))\\s*$', re.I)
STOPWORDS = set('a an and are as at be by for from has have in into is it its of on or that the their this to was were will with what which who how why when where can could should would about over under than then there these those our your we you they i'.split())
_bm25 = {'key': None}
MODES = ['file', 'items', 'html', 'api', 'remote_file', 'feed', 'bulk']
KIND_MODE = {'LIVE_RSS': 'feed', 'LIVE_API': 'api', 'REMOTE_FILE': 'remote_file', 'LIVE_WEB': 'html', 'LOCAL_FILE': 'file'}
API_KEY_ENV = {'api.nal.usda.gov': 'USDA_API_KEY', 'api.openalex.org': 'OPENALEX_API_KEY'}
SECRET_PARAMS = {'api_key', 'apikey', 'key', 'token', 'access_token', 'auth', 'signature'}
COVERAGE_TARGET = (100, 300)
STATE.mkdir(parents=True, exist_ok=True)
