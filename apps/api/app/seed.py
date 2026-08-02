import asyncio

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import Role, User

ROLES = ("administrator", "coordinator", "volunteer", "field_responder")


async def seed() -> None:
    async with SessionLocal() as session:
        roles = {}
        for name in ROLES:
            role = await session.scalar(select(Role).where(Role.name == name))
            if role is None:
                role = Role(name=name)
                session.add(role)
                await session.flush()
            roles[name] = role
        email = "coordinator@reliefpulse.local"
        user = await session.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(
                email=email,
                full_name="Development Coordinator",
                password_hash=hash_password("ReliefPulseDev!2026"),
                roles=[roles["coordinator"]],
            )
            session.add(user)
        await session.commit()
        print(f"Seeded development user: {email}")


if __name__ == "__main__":
    asyncio.run(seed())
