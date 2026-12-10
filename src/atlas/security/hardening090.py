"""Bounded resilience and keyed audit primitives for local deployments."""
import hashlib
import hmac
import json
import threading
import time
from collections import OrderedDict

class CircuitOpen(RuntimeError): pass

class Resilience:
    def __init__(self, attempts=3, threshold=3, cooldown=30, concurrency=4):
        self.attempts=attempts; self.threshold=threshold; self.cooldown=cooldown
        self.lock=threading.Lock(); self.slots=threading.BoundedSemaphore(concurrency)
        self.failures=0; self.until=0; self.probe=False
    def call(self, fn):
        with self.slots:
            with self.lock:
                if self.until and (time.monotonic()<self.until or self.probe): raise CircuitOpen()
                if self.until: self.probe=True
            try:
                for i in range(self.attempts):
                    try: result=fn(); break
                    except (OSError, TimeoutError):
                        if i+1==self.attempts: raise
                        time.sleep(min(2**i*.1,2))
                with self.lock: self.failures=0; self.until=0
                return result
            except (OSError, TimeoutError):
                with self.lock:
                    self.failures+=1
                    if self.failures>=self.threshold or self.probe: self.until=time.monotonic()+self.cooldown
                raise
            finally:
                with self.lock: self.probe=False

class ScopedCache:
    def __init__(self, capacity=128, ttl=60):
        self.capacity=capacity; self.ttl=ttl; self.items=OrderedDict(); self.lock=threading.Lock()
    def get(self, scope, key):
        with self.lock:
            k=(scope,key); item=self.items.pop(k,None)
            if item and item[0]>time.monotonic():
                self.items[k]=item; return item[1]
    def put(self, scope, key, value):
        with self.lock:
            k=(scope,key); self.items.pop(k,None); self.items[k]=(time.monotonic()+self.ttl,value)
            while len(self.items)>self.capacity: self.items.popitem(last=False)
    def clear(self):
        with self.lock: self.items.clear()

def audit_mac(key, previous, event):
    payload=json.dumps([previous,event],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
    return hmac.new(key,payload,hashlib.sha256).hexdigest()

def verify_chain(key, rows, expected_head=None):
    previous=''
    for event, signature in rows:
        if not hmac.compare_digest(audit_mac(key,previous,event),signature): return False
        previous=signature
    return expected_head is None or hmac.compare_digest(previous,expected_head)
