"""Router de autenticação."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends

from fastapi_clean_arch.application.dto import LoginInput
from fastapi_clean_arch.application.use_cases import AuthenticateCustomer
from fastapi_clean_arch.interfaces.http.deps import get_authenticate
from fastapi_clean_arch.interfaces.http.schemas import TokenRequest, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Autentica e emite JWT de acesso",
    responses={401: {"description": "Credenciais inválidas (Problem Details)"}},
)
def issue_token(
    payload: TokenRequest,
    use_case: Annotated[AuthenticateCustomer, Depends(get_authenticate)],
) -> TokenResponse:
    token = use_case.execute(LoginInput(email=str(payload.email), password=payload.password))
    return TokenResponse.model_validate(asdict(token))
