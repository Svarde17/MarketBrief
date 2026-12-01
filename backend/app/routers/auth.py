import secrets

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
import httpx
import jwt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.db import get_db
from app.deps import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    get_current_user,
    verify_csrf,
)
from app.models.user import User
from app.schemas.auth import LoginRequest, SignupRequest, UserResponse
from app.security import (
    create_access_token,
    generate_csrf_token,
    hash_password,
    verify_password,
)
from app.services.oidc import (
    build_google_auth_url,
    exchange_code_for_tokens,
    verify_google_id_token,
)

OAUTH_STATE_COOKIE = "mb_oauth_state"
OAUTH_NONCE_COOKIE = "mb_oauth_nonce"

router = APIRouter(prefix="/auth", tags=["auth"])


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _set_auth_cookies(response: Response, user: User) -> None:
    max_age = settings.access_token_expire_minutes * 60
    access_token = create_access_token(str(user.id))
    csrf_token = generate_csrf_token()

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=max_age,
        path="/",
    )


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")


@router.post(
    "/signup",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def signup(
    payload: SignupRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    normalized_email = _normalize_email(payload.email)
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        email=normalized_email,
        auth_provider="local",
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )
    db.refresh(user)
    _set_auth_cookies(response, user)
    return user


@router.post("/login", response_model=UserResponse)
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    normalized_email = _normalize_email(payload.email)
    user = db.scalar(select(User).where(User.email == normalized_email))

    if (
        user is None
        or not user.is_active
        or user.hashed_password is None
        or not verify_password(payload.password, user.hashed_password)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    _set_auth_cookies(response, user)
    return user


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user


@router.post("/logout", dependencies=[Depends(verify_csrf)])
def logout(response: Response) -> dict[str, str]:
    _clear_auth_cookies(response)
    return {"detail": "Logged out."}


def _resolve_or_link_google_user(
    db: Session, google_sub: str, email: str
) -> User:
    """Find by google_sub first; otherwise safely link an existing verified email."""
    normalized_email = _normalize_email(email)

    user = db.scalar(select(User).where(User.google_sub == google_sub))
    if user is not None:
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is disabled.",
            )
        return user

    existing_by_email = db.scalar(
        select(User).where(User.email == normalized_email)
    )
    if existing_by_email is not None:
        if existing_by_email.google_sub is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Email is already linked to a different Google account.",
            )
        if not existing_by_email.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is disabled.",
            )
        existing_by_email.google_sub = google_sub
        db.commit()
        db.refresh(existing_by_email)
        return existing_by_email

    user = User(
        email=normalized_email,
        auth_provider="google",
        google_sub=google_sub,
        hashed_password=None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/google/login")
def google_login() -> RedirectResponse:
    if not settings.google_client_id or not settings.google_client_secret:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google sign-in is not configured.",
        )

    state = secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(32)
    response = RedirectResponse(
        url=build_google_auth_url(state=state, nonce=nonce),
        status_code=status.HTTP_302_FOUND,
    )
    cookie_opts = {
        "httponly": True,
        "samesite": "lax",
        "secure": settings.cookie_secure,
        "max_age": 300,
        "path": "/",
    }
    response.set_cookie(key=OAUTH_STATE_COOKIE, value=state, **cookie_opts)
    response.set_cookie(key=OAUTH_NONCE_COOKIE, value=nonce, **cookie_opts)
    return response


@router.get("/google/callback")
def google_callback(
    request: Request,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db),
) -> RedirectResponse:
    if error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Google sign-in failed: {error}",
        )

    cookie_state = request.cookies.get(OAUTH_STATE_COOKIE)
    cookie_nonce = request.cookies.get(OAUTH_NONCE_COOKIE)
    if (
        not code
        or not state
        or not cookie_state
        or not cookie_nonce
        or not secrets.compare_digest(cookie_state, state)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OAuth state.",
        )

    try:
        tokens = exchange_code_for_tokens(code)
        id_token = tokens.get("id_token")
        if not id_token:
            raise ValueError("Missing id_token in Google response.")
        claims = verify_google_id_token(id_token, expected_nonce=cookie_nonce)
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
    except (httpx.HTTPError, jwt.PyJWTError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not verify Google sign-in.",
        ) from exc

    user = _resolve_or_link_google_user(
        db=db,
        google_sub=claims["sub"],
        email=claims["email"],
    )

    response = RedirectResponse(
        url=settings.frontend_url, status_code=status.HTTP_302_FOUND
    )
    _set_auth_cookies(response, user)
    response.delete_cookie(key=OAUTH_STATE_COOKIE, path="/")
    response.delete_cookie(key=OAUTH_NONCE_COOKIE, path="/")
    return response
