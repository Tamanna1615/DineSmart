"""Persistent semantic memory for DineSmartAI.

The memory layer is deliberately best-effort: restaurant operation must not fail
just because an embedding provider is unavailable.
"""
from __future__ import annotations
import json, logging, os, tempfile, threading, time
from collections import OrderedDict
from datetime import datetime, timezone
import numpy as np
from dotenv import load_dotenv
load_dotenv()

log = logging.getLogger("DineSmartAI.Memory")
try:
    from google import genai
    from google.genai import types
except Exception:
    genai = None; types = None
try:
    from key_manager import KeyManager
except Exception:
    class KeyManager:  # minimal no-op stub when key_manager.py is unavailable
        _instance = None
        _lock = __import__("threading").Lock()

        def __new__(cls):
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._keys = [k.strip() for k in os.environ.get("GEMINI_API_KEYS", "").split(",") if k.strip()] or ([os.environ.get("GEMINI_API_KEY")] if os.environ.get("GEMINI_API_KEY") else [])
                    cls._instance._idx = 0
            return cls._instance

        def get_current_key(self): return self._keys[self._idx] if self._keys else None
        def rotate_key(self): return False
        def iter_keys(self):
            for i, k in enumerate(self._keys):
                self._idx = i
                yield k
        def mark_success(self, key):
            try: self._idx = self._keys.index(key)
            except ValueError: pass
        def key_count(self): return len(self._keys)


def _cosine(query, matrix):
    q=np.asarray(query,dtype=float); m=np.asarray(matrix,dtype=float)
    if m.ndim != 2 or not len(m): return np.array([])
    qn=np.linalg.norm(q); mn=np.linalg.norm(m,axis=1)
    denom=qn*mn; dots=m@q
    return np.divide(dots,denom,out=np.zeros_like(dots,dtype=float),where=denom>0)


class SimpleVectorMemory:
    def __init__(self, persist_path=None, max_cache=100):
        base=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        self.persist_path=persist_path or os.path.join(base,"brain_data.json")
        self._lock=threading.RLock(); self._cache=OrderedDict(); self._max_cache=max_cache
        self.knowledge=[]; self._client=None; self._configure_genai(); self.load()

    def _configure_genai(self):
        key=KeyManager().get_current_key() if KeyManager else None
        if genai and key:
            try: self._client=genai.Client(api_key=key)
            except Exception as exc: log.warning("Embedding client unavailable: %s",exc)

    def load(self):
        with self._lock:
            try:
                with open(self.persist_path,"r",encoding="utf-8") as f: data=json.load(f)
                self.knowledge=data if isinstance(data,list) else []
            except FileNotFoundError: self.knowledge=[]
            except Exception as exc: log.warning("Memory load failed: %s",exc); self.knowledge=[]

    def save(self):
        os.makedirs(os.path.dirname(self.persist_path),exist_ok=True)
        directory=os.path.dirname(self.persist_path) or "."
        fd,tmp=tempfile.mkstemp(prefix=".brain_",suffix=".json",dir=directory)
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(self.knowledge,f,ensure_ascii=False)
            os.replace(tmp,self.persist_path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)

    def embed_text(self, text, task_type="RETRIEVAL_DOCUMENT"):
        if not self._client:
            return None
        model = os.environ.get("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2")
        km = KeyManager()
        last_exc = None
        for key in km.iter_keys():
            try:
                # Reconfigure client with the current key before each attempt
                if genai:
                    try:
                        self._client = genai.Client(api_key=key)
                    except Exception as cfg_exc:
                        log.warning("Embedding client reconfigure failed: %s", cfg_exc)
                        continue
                cfg = None
                if types:
                    try:
                        cfg = types.EmbedContentConfig(task_type=task_type)
                    except Exception:
                        cfg = None
                kwargs = {"model": model, "contents": text}
                if cfg is not None:
                    kwargs["config"] = cfg
                response = self._client.models.embed_content(**kwargs)
                emb = getattr(response, "embeddings", None) or []
                if not emb:
                    return None
                values = getattr(emb[0], "values", None)
                km.mark_success(key)
                return list(values) if values is not None else None
            except Exception as exc:
                err = str(exc).lower()
                if any(t in err for t in ("429", "quota", "resource_exhausted", "rate")):
                    log.warning("Embedding: key quota hit, trying next. (%s)", exc)
                    last_exc = exc
                    continue
                log.warning("Embedding failed: %s", exc)
                return None
        log.warning("Embedding: all keys exhausted. Last error: %s", last_exc)
        return None

    def add(self,text,meta=None):
        text=str(text or "").strip()
        if not text: return None
        embedding=self.embed_text(text,"RETRIEVAL_DOCUMENT")
        entry={"id":f"mem-{int(time.time()*1000)}-{len(self.knowledge)}","text":text,"meta":meta or {},"embedding":embedding,"timestamp":datetime.now(timezone.utc).isoformat()}
        with self._lock:
            self.knowledge.append(entry); self._cache.clear(); self.save()
        return entry["id"]

    def query(self,query,n_results=5):
        query=str(query or "").strip()
        if not query: return []
        key=(query,int(n_results))
        with self._lock:
            if key in self._cache:
                self._cache.move_to_end(key); return self._cache[key]
            q=self.embed_text(query,"RETRIEVAL_QUERY")
            if q is None: return []
            valid=[x for x in self.knowledge if x.get("embedding")]
            if not valid: return []
            scores=_cosine(q,[x["embedding"] for x in valid])
            order=np.argsort(scores)[::-1][:max(1,int(n_results))]
            result=[{"content":valid[i]["text"],"meta":valid[i].get("meta",{}),"score":float(scores[i])} for i in order if scores[i]>0]
            self._cache[key]=result
            while len(self._cache)>self._max_cache: self._cache.popitem(last=False)
            return result

    def count(self): return len(self.knowledge)


class AgentMemory:
    _instance=None; _instance_lock=threading.Lock()
    def __new__(cls):
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance=super().__new__(cls)
                cls._instance._initialized=False
            return cls._instance
    def __init__(self):
        if getattr(self,"_initialized",False): return
        self._initialized=True; self._lock=threading.RLock(); self.dataspace_log=[]
        self.simple_memory=SimpleVectorMemory()
    def log_thought(self,agent,thought):
        with self._lock:
            self.dataspace_log.append({"timestamp":datetime.now(timezone.utc).isoformat(),"agent":agent,"thought":str(thought)})
            self.dataspace_log=self.dataspace_log[-50:]
    def add_knowledge(self,text,meta=None): return self.simple_memory.add(text,meta)
    def get_knowledge_count(self): return self.simple_memory.count()
    def query_knowledge(self,query,n_results=5): return self.simple_memory.query(query,n_results)
    def get_dataspace_stream(self):
        with self._lock: return list(self.dataspace_log)
    def clear_short_term(self):
        with self._lock: self.dataspace_log.clear()
