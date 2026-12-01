from typing import Any
from urllib.parse import urlencode

import httpx
import jwt

from app.config import settings

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")

_jwks_client = jwt.PyJWKClient(GOOGLE_JWKS_URL)


def build_google_auth_url(state: str, nonce: str) -> str:
    """Build the Google OpenID Connect authorization URL."""
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": "openid email profile",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def exchange_code_for_tokens(code: str) -> dict[str, Any]:
    """Exchange a Google authorization code for OAuth/OIDC tokens."""
    with httpx.Client(timeout=10.0) as client:
        resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "code": code,
                "client_id": settings.google_client_id,
                "client_secret": settings.google_client_secret,
                "redirect_uri": settings.google_redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        resp.raise_for_status()
        return resp.json()


def verify_google_id_token(id_token: str, expected_nonce: str) -> dict[str, Any]:
    """Verify Google's RS256 ID token signature, audience, issuer, and nonce."""
    signing_key = _jwks_client.get_signing_key_from_jwt(id_token)
    claims = jwt.decode(
        id_token,
        signing_key.key,
        algorithms=["RS256"],
        audience=settings.google_client_id,
        issuer=GOOGLE_ISSUERS,
    )
    if claims.get("nonce") != expected_nonce:
        raise ValueError("Invalid OIDC nonce.")
    if claims.get("email_verified") is not True:
        raise PermissionError("Google account email is not verified.")
    if not claims.get("sub") or not claims.get("email"):
        raise ValueError("Google ID token missing required claims.")
    return claims
