
"""OIDC identity validation with an explicit trusted key resolver."""

from urllib.parse import urlsplit

from atlas.security.enterprise_accounts import valid_identity


def validate_https_url(value):

    if not isinstance(value, str):
        raise ValueError("HTTPS URL required")

    if value != value.strip() or not value.isprintable():
        raise ValueError("Invalid identity endpoint")

    parsed = urlsplit(value)

    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("Invalid HTTPS identity endpoint")

    # Validate port syntax.
    parsed.port

    return value


class OIDCResolver:

    def __init__(
        self,
        issuer,
        audience,
        jwks_url,
        lookup,
        *,
        key_resolver=None,
    ):
        import jwt

        self.issuer = validate_https_url(issuer)
        self.jwks_url = validate_https_url(jwks_url)

        if not valid_identity(audience):
            raise ValueError("Invalid audience")

        if not callable(lookup):
            raise TypeError("Trusted identity lookup required")

        if not callable(key_resolver):
            raise PermissionError(
                "Explicit trusted key resolver required"
            )

        self.jwt = jwt
        self.audience = audience
        self.lookup = lookup
        self.key_resolver = key_resolver

    def __call__(self, token):

        if (
            not isinstance(token, str)
            or not 0 < len(token) <= 16384
        ):
            raise PermissionError("Invalid identity")

        try:
            header = self.jwt.get_unverified_header(token)

            if header.get("alg") != "RS256":
                raise PermissionError("Invalid identity")

            key = self.key_resolver(token)

            claims = self.jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.audience,
                options={
                    "require": [
                        "exp", "iat", "sub", "iss", "aud"
                    ]
                },
            )

            if not valid_identity(claims["sub"]):
                raise PermissionError("Invalid identity")

            # Tenant, user, roles and domains must come from
            # the trusted local account registry.
            return self.lookup(
                claims["iss"],
                claims["sub"],
            )

        except (
            self.jwt.PyJWTError,
            KeyError,
            LookupError,
            ValueError,
            TypeError,
            OSError,
            PermissionError,
        ) as exc:

            raise PermissionError(
                "Invalid identity"
            ) from exc
