"""Router de clientes: cadastro público, perfil próprio e listagem admin."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status

from fastapi_clean_arch.application.dto import (
    CreateCustomerInput,
    GetCustomerInput,
    ListCustomersInput,
)
from fastapi_clean_arch.application.scopes import ADMIN, CUSTOMERS_READ
from fastapi_clean_arch.application.use_cases import CreateCustomer, GetCustomer, ListCustomers
from fastapi_clean_arch.interfaces.http.deps import (
    Principal,
    PrincipalDep,
    get_create_customer,
    get_get_customer,
    get_list_customers,
    require_scopes,
)
from fastapi_clean_arch.interfaces.http.schemas import (
    CustomerCreate,
    CustomerPageResponse,
    CustomerResponse,
)

router = APIRouter(prefix="/customers", tags=["customers"])

LimitQuery = Annotated[int, Query(ge=1, le=100, description="Itens por página (máx. 100)")]
OffsetQuery = Annotated[int, Query(ge=0, le=1_000_000, description="Deslocamento da paginação")]


@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cadastra um cliente",
    responses={409: {"description": "E-mail já cadastrado"}},
)
def create_customer(
    payload: CustomerCreate,
    response: Response,
    use_case: Annotated[CreateCustomer, Depends(get_create_customer)],
) -> CustomerResponse:
    dto = use_case.execute(
        CreateCustomerInput(name=payload.name, email=str(payload.email), password=payload.password)
    )
    response.headers["Location"] = f"/customers/{dto.id}"
    return CustomerResponse.model_validate(asdict(dto))


@router.get(
    "/me",
    response_model=CustomerResponse,
    summary="Perfil do cliente autenticado",
)
def get_me(
    principal: PrincipalDep,
    use_case: Annotated[GetCustomer, Depends(get_get_customer)],
) -> CustomerResponse:
    dto = use_case.execute(
        GetCustomerInput(
            customer_id=principal.customer_id,
            requester_id=principal.customer_id,
            is_admin=principal.is_admin,
        )
    )
    return CustomerResponse.model_validate(asdict(dto))


@router.get(
    "",
    response_model=CustomerPageResponse,
    summary="Lista clientes (admin)",
    responses={403: {"description": "Escopo admin ausente"}},
)
def list_customers(
    use_case: Annotated[ListCustomers, Depends(get_list_customers)],
    _: Annotated[Principal, Depends(require_scopes(ADMIN))],
    limit: LimitQuery = 20,
    offset: OffsetQuery = 0,
) -> CustomerPageResponse:
    page = use_case.execute(ListCustomersInput(limit=limit, offset=offset))
    return CustomerPageResponse(
        items=[CustomerResponse.model_validate(asdict(item)) for item in page.items],
        total=page.total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/{customer_id}",
    response_model=CustomerResponse,
    summary="Consulta cliente (próprio ou admin)",
    responses={404: {"description": "Cliente inexistente ou inacessível"}},
)
def get_customer(
    customer_id: UUID,
    principal: Annotated[Principal, Depends(require_scopes(CUSTOMERS_READ))],
    use_case: Annotated[GetCustomer, Depends(get_get_customer)],
) -> CustomerResponse:
    dto = use_case.execute(
        GetCustomerInput(
            customer_id=customer_id,
            requester_id=principal.customer_id,
            is_admin=principal.is_admin,
        )
    )
    return CustomerResponse.model_validate(asdict(dto))
