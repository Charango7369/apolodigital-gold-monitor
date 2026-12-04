"""Repositorio de acceso a datos para usuarios y membresías."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models.global_models import User


@dataclass(frozen=True, slots=True)
class MembershipRecord:
    """Membresía resuelta mediante función acotada SECURITY DEFINER."""

    tenant_id: UUID
    tenant_slug: str
    commercial_name: str
    city_focus: str
    role: str


class UserRepository:
    """Operaciones de persistencia sobre usuarios globales."""

    def get_by_id(self, session: Session, user_id: UUID) -> User | None:
        return session.get(User, user_id)

    def get_by_email(self, session: Session, email: str) -> User | None:
        stmt = select(User).where(func.lower(User.email) == email.strip().lower())
        return session.scalar(stmt)

    def create_user(
        self,
        session: Session,
        *,
        email: str,
        password_hash: str,
        full_name: str,
        is_platform_admin: bool = False,
    ) -> User:
        user = User(
            email=email.strip().lower(),
            password_hash=password_hash,
            full_name=full_name.strip(),
            is_active=True,
            is_platform_admin=is_platform_admin,
        )
        session.add(user)
        session.flush()
        return user

    def list_active_memberships(self, session: Session, user_id: UUID) -> list[MembershipRecord]:
        session.execute(
            text("SELECT set_config('app.current_user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )
        rows = session.execute(
            text(
                "SELECT tenant_id, tenant_slug, commercial_name, city_focus, role "
                "FROM app_auth_user_memberships(:user_id)"
            ),
            {"user_id": user_id},
        ).all()
        return [
            MembershipRecord(
                tenant_id=row.tenant_id,
                tenant_slug=row.tenant_slug,
                commercial_name=row.commercial_name,
                city_focus=row.city_focus,
                role=row.role,
            )
            for row in rows
        ]
