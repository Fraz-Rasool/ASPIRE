"""Database record models and validated request bodies."""
from . import context as state
from .context import BaseModel, Column, DeclarativeBase, Field, Float, JSON, String, Text


class Base(DeclarativeBase):pass

state.Base = Base


class Source(state.Base):
 __tablename__='data_source'
 id=Column(String,primary_key=True);data=Column(JSON,nullable=False)

state.Source = Source


class Job(state.Base):
 __tablename__='ingestion_job'
 id=Column(String,primary_key=True);source_id=Column(String);status=Column(String,index=True);payload=Column(JSON);result=Column(JSON);created=Column(String);finished=Column(String)

state.Job = Job


class Document(state.Base):
 __tablename__='market_document'
 id=Column(String,primary_key=True);source_id=Column(String,index=True);digest=Column(String,index=True);url=Column(Text);data=Column(JSON)

state.Document = Document


class Observation(state.Base):
 __tablename__='market_observation'
 id=Column(String,primary_key=True);document_id=Column(String,index=True);metric=Column(String,index=True);value=Column(Float);unit=Column(String);period=Column(String,index=True);geography=Column(String);data=Column(JSON)

state.Observation = Observation


class Ingest(BaseModel):
 source_id:str;items:list[dict]=Field(default_factory=list,max_length=200);mode:str='items'

state.Ingest = Ingest


class Query(BaseModel):
 text:str=Field(min_length=3);domain:str='';geography:str='';top_k:int=Field(default=5,ge=1,le=20);include_background:bool=False
 min_similarity:float=Field(default=.55,ge=0,le=1)            # vector-only threshold (bge scale), used when no reranker is available
 min_relevance:float=Field(default=state.RERANK_MIN,ge=0,le=1)      # reranker probability threshold
 include_synthetic:bool=False                                 # synthetic datasets are never evidence by default
 include_below_threshold:bool=False

state.Query = Query


class CollectLog(BaseModel):
 source_id:str;status:str='failed';error:str='';items:int=0

state.CollectLog = CollectLog


class Links(BaseModel):
 source_id:str;urls:list[str]=Field(default_factory=list,max_length=2000);max_links:int=Field(default=15,ge=1,le=100)

state.Links = Links


class Alert(BaseModel):
 workflow:str='';node:str='';message:str='';execution_url:str='';severity:str='error'

state.Alert = Alert
