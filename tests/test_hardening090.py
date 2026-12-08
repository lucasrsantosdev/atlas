import pytest
from atlas.security.hardening090 import Resilience,CircuitOpen,ScopedCache,audit_mac,verify_chain

def test_circuit():
    r=Resilience(attempts=1,threshold=1)
    def fail(): raise OSError('offline')
    with pytest.raises(OSError): r.call(fail)
    with pytest.raises(CircuitOpen): r.call(lambda: 1)
    assert Resilience().call(lambda: 42)==42

def test_cache_scope():
    c=ScopedCache(capacity=1);c.put(('a','reader'),'q','secret')
    assert c.get(('b','reader'),'q') is None
    assert c.get(('a','reader'),'q')=='secret'
    c.put(('b','reader'),'q','other');assert c.get(('a','reader'),'q') is None
    c.clear();assert c.get(('b','reader'),'q') is None

def test_audit():
    k=b'test'; e={'action':'read'}; h=audit_mac(k,'',e)
    assert verify_chain(k,[(e,h)],h)
    assert not verify_chain(k,[({'action':'write'},h)],h)
    assert not verify_chain(k,[],h)
