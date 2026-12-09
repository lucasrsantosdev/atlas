import pytest
from atlas.security.enterprise_accounts import Accounts
from atlas.security.release_identity import configured_oidc


def test_principal_is_server_side_and_revocable(tmp_path):
    store = Accounts(tmp_path / 'accounts.db')
    store.create('a', 'reader', 'long-password-123', ['industrial'], ['reader'])
    assert store.principal('a', 'reader') == ('a', 'reader', frozenset({'industrial'}), frozenset({'reader'}))
    with pytest.raises(PermissionError):
        store.principal('b', 'reader')
    store.disable('a', 'reader')
    with pytest.raises(PermissionError):
        store.principal('a', 'reader')


def test_oidc_opt_in(monkeypatch):
    monkeypatch.delenv('ATLAS_OIDC_ISSUER', raising=False)
    assert configured_oidc(None) is None
