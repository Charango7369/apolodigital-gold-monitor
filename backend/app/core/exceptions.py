"""Excepciones de dominio y mapeo centralizado de errores HTTP."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Excepción base controlada de la aplicación."""

    def __init__(
        self,
        message: str,
        code: str = "app_error",
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class AuthenticationError(AppError):
    """Error de credenciales o token inválido."""

    def __init__(self, message: str = "Credenciales inválidas") -> None:
        super().__init__(
            message=message,
            code="authentication_error",
            status_code=status.HTTP_401_UNAUTHORIZED,
        )


class AuthorizationError(AppError):
    """Error de permisos o acceso cruzado entre empresas."""

    def __init__(self, message: str = "Permisos insuficientes") -> None:
        super().__init__(
            message=message,
            code="authorization_error",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class NotFoundError(AppError):
    """Recurso no encontrado dentro del alcance autorizado."""

    def __init__(self, message: str = "Recurso no encontrado") -> None:
        super().__init__(
            message=message,
            code="not_found",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class ConflictError(AppError):
    """Conflicto de unicidad o estado de negocio."""

    def __init__(self, message: str = "Conflicto de estado") -> None:
        super().__init__(
            message=message,
            code="conflict",
            status_code=status.HTTP_409_CONFLICT,
        )


class RateLimitError(AppError):
    """Límite de intentos o peticiones excedido."""

    def __init__(self, message: str = "Demasiados intentos. Intente nuevamente más tarde.") -> None:
        super().__init__(
            message=message,
            code="rate_limit_exceeded",
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )


class PlanLimitError(AppError):
    """Cuota o función restringida por el plan de suscripción del tenant."""

    def __init__(self, message: str = "Límite de plan alcanzado") -> None:
        super().__init__(
            message=message,
            code="plan_limit_exceeded",
            status_code=status.HTTP_403_FORBIDDEN,
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Registra manejadores globales para respuestas JSON uniformes."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )
