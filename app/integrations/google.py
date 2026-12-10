from dataclasses import dataclass
from functools import partial

from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.id_token import verify_oauth2_token
from requests import Session


class InvalidGoogleCredential(Exception):
    pass


class GoogleVerificationUnavailable(Exception):
    pass


@dataclass(frozen=True)
class GoogleIdentity:
    subject: str
    email: str
    display_name: str | None
    issued_at: int


def verify_google_credential(credential: str, client_id: str) -> GoogleIdentity:
    try:
        with Session() as session:
            transport = partial(GoogleRequest(session=session), timeout=5)
            claims = verify_oauth2_token(credential, transport, audience=client_id)
    except TransportError:
        raise GoogleVerificationUnavailable from None
    except (GoogleAuthError, ValueError, TypeError, KeyError):
        raise InvalidGoogleCredential from None

    subject = claims.get("sub")
    email = claims.get("email")
    issued_at = claims.get("iat")
    if (
        not isinstance(subject, str)
        or not 1 <= len(subject) <= 255
        or not subject.isascii()
        or not subject.isprintable()
        or not isinstance(email, str)
        or not 3 <= len(email) <= 254
        or "@" not in email
        or not email.isprintable()
        or claims.get("email_verified") is not True
        or type(issued_at) is not int
    ):
        raise InvalidGoogleCredential

    name = claims.get("name")
    display_name = None
    if isinstance(name, str) and name.strip().isprintable():
        display_name = name.strip()[:200]
    return GoogleIdentity(subject=subject, email=email, display_name=display_name, issued_at=issued_at)
