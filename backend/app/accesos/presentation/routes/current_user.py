from fastapi import APIRouter, Depends

from app.accesos.domain.entities import Usuario
from app.accesos.presentation.dependencies.current_user import usuario_actual
from app.accesos.presentation.schemas.current_user_response import CurrentUserResponse
from app.accesos.presentation.schemas.login_response import LoginResponse
from app.accesos.application.ports.token_service import TokenService
from app.config.providers import proveer_tokens

router = APIRouter()


@router.get("/yo", response_model=CurrentUserResponse)
async def obtener_perfil(usuario: Usuario = Depends(usuario_actual)) -> CurrentUserResponse:
    return CurrentUserResponse(
        id=usuario.id,
        identificador_acceso=usuario.identificador_acceso,
        rol=usuario.rol,
    )


@router.post('/renovar', response_model=LoginResponse)
async def renovar_sesion(usuario: Usuario = Depends(usuario_actual),
                         tokens: TokenService = Depends(proveer_tokens)) -> LoginResponse:
    return LoginResponse(access_token=tokens.emitir(str(usuario.id), usuario.rol))
