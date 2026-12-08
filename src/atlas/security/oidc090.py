"""OIDC bearer validation with explicit server-side tenant mapping."""
class OIDCResolver:
    def __init__(self, issuer, audience, jwks_url, lookup):
        import jwt
        if not issuer.startswith('https://') or not jwks_url.startswith('https://'): raise ValueError('HTTPS required')
        self.jwt=jwt; self.issuer=issuer; self.audience=audience; self.lookup=lookup
        self.keys=jwt.PyJWKClient(jwks_url,timeout=5)
    def __call__(self, token):
        try:
            key=self.keys.get_signing_key_from_jwt(token)
            claims=self.jwt.decode(token,key.key,algorithms=['RS256'],issuer=self.issuer,audience=self.audience,options={'require':['exp','iat','sub','iss','aud']})
            return self.lookup(claims['iss'],claims['sub'])
        except (self.jwt.PyJWTError,KeyError,LookupError) as exc: raise PermissionError('Invalid identity') from exc
