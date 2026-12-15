import base64
import hashlib
import hmac
import json
import time

from config.settings import settings


TOKEN_LIFETIME_SECONDS = 12 * 60 * 60
TOKEN_ISSUER = "ai-knowledge-assistant"


def _encode_segment(value):
    encoded = base64.urlsafe_b64encode(
        json.dumps(value, separators=(",", ":")).encode("utf-8")
    )
    return encoded.rstrip(b"=").decode("ascii")


def _secret_key():
    secret = settings.JWT_SECRET_KEY
    if not secret or len(secret.encode("utf-8")) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY must be configured with at least 32 characters."
        )
    return secret.encode("utf-8")


def create_access_token(user_id):
    now = int(time.time())
    header = _encode_segment({"alg": "HS256", "typ": "JWT"})
    payload = _encode_segment({
        "sub": user_id,
        "iss": TOKEN_ISSUER,
        "iat": now,
        "exp": now + TOKEN_LIFETIME_SECONDS,
    })
    signing_input = f"{header}.{payload}".encode("ascii")
    signature = hmac.new(
        _secret_key(),
        signing_input,
        hashlib.sha256,
    ).digest()
    encoded_signature = base64.urlsafe_b64encode(signature)
    return (
        f"{header}.{payload}."
        f"{encoded_signature.rstrip(b'=').decode('ascii')}"
    )


def decode_access_token(token):
    try:
        header_segment, payload_segment, signature_segment = token.split(".")
        signing_input = f"{header_segment}.{payload_segment}".encode("ascii")
        supplied_signature = base64.urlsafe_b64decode(
            signature_segment + "=" * (-len(signature_segment) % 4)
        )
        expected_signature = hmac.new(
            _secret_key(),
            signing_input,
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(supplied_signature, expected_signature):
            raise ValueError("Invalid token signature.")

        payload = json.loads(base64.urlsafe_b64decode(
            payload_segment + "=" * (-len(payload_segment) % 4)
        ))
        header = json.loads(base64.urlsafe_b64decode(
            header_segment + "=" * (-len(header_segment) % 4)
        ))
        if (
            header.get("alg") != "HS256"
            or payload.get("iss") != TOKEN_ISSUER
            or not isinstance(payload.get("sub"), str)
            or not isinstance(payload.get("exp"), int)
            or payload["exp"] <= int(time.time())
        ):
            raise ValueError("Invalid or expired token.")
        return payload
    except (AttributeError, TypeError, UnicodeDecodeError, ValueError):
        raise ValueError("Invalid or expired token.") from None