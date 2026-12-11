"""Explicit OIDC subject bindings; never trust tenant or role claims from tokens."""
import json
import os
from pathlib import Path
from .enterprise_accounts import valid_identity


def configured_oidc(store, *, key_resolver=None):
    issuer = os.getenv('ATLAS_OIDC_ISSUER')
    if not issuer:
        return None
    from .oidc090 import OIDCResolver
    audience = os.environ['ATLAS_OIDC_AUDIENCE']
    jwks = os.environ['ATLAS_OIDC_JWKS_URL']
    bindings = json.loads(Path(os.environ['ATLAS_OIDC_BINDINGS_FILE']).read_text())
    if not isinstance(bindings, dict):
        raise ValueError('Invalid subject bindings')

    for subject, identity in bindings.items():

        if (
            not valid_identity(subject)
            or not isinstance(identity, list)
            or len(identity) != 2
            or not all(valid_identity(v) for v in identity)
        ):
            raise ValueError('Invalid subject binding')

    def lookup(iss, sub):
        if iss != issuer or sub not in bindings:
            raise PermissionError('Unmapped identity')
        tenant, user = bindings[sub]
        return store.principal(tenant, user)

    return OIDCResolver(
        issuer,
        audience,
        jwks,
        lookup,
        key_resolver=key_resolver,
    )
