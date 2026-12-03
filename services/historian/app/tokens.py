import jwt
import uuid

class InvalidToken(Exception):
    pass

def verify_token(token, key, issuer, audience) -> uuid.UUID:
    try:
        claims = jwt.decode(
            token,
            key,
            algorithms = ["RS256"],
            issuer     = issuer,
            audience   = audience,
            options    = {"require": ["exp", "iat", "sub", "iss", "aud"]},
            leeway     = 30
        )
    except jwt.InvalidTokenError as exc:
        raise InvalidToken(str(exc)) from exc
    try:
        return uuid.UUID(str(claims["sub"]))
    except ValueError as exc:
        raise InvalidToken("sub is not a player id") from exc
