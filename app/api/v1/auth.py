from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
    verify_unknown_user_password,
)
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserCreate, UserRead
from app.schemas.errors import ProblemDetail

router = APIRouter()


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"model": ProblemDetail, "description": "Email já cadastrado"},
        422: {"model": ProblemDetail, "description": "Dados inválidos"},
    },
    summary="Cria uma conta",
)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> User:
    user = User(email=str(payload.email), password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Já existe uma conta com este email.",
        ) from None
    db.refresh(user)
    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"model": ProblemDetail, "description": "Credenciais inválidas"},
        422: {"model": ProblemDetail, "description": "Dados inválidos"},
    },
    summary="Autentica e emite token de acesso",
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == str(payload.email)))
    if user is None:
        verify_unknown_user_password(payload.password)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    settings = get_settings()
    return TokenResponse(
        access_token=create_access_token(user.id),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.get(
    "/me",
    response_model=UserRead,
    responses={401: {"model": ProblemDetail, "description": "Não autenticado"}},
    summary="Retorna a conta autenticada",
)
def read_current_user(current_user: User = Depends(get_current_user)) -> User:
    return current_user
