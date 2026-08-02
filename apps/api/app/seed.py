import asyncio

from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import (
    FieldTeam,
    InventoryItem,
    ReliefCenter,
    Role,
    ServiceCapability,
    TeamStatus,
    User,
)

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
        users = (
            ("coordinator@reliefpulse.local", "Development Coordinator", "coordinator"),
            ("responder@reliefpulse.local", "Development Field Responder", "field_responder"),
        )
        for email, full_name, role_name in users:
            user = await session.scalar(select(User).where(User.email == email))
            if user is None:
                session.add(
                    User(
                        email=email,
                        full_name=full_name,
                        password_hash=hash_password("ReliefPulseDev!2026"),
                        roles=[roles[role_name]],
                    )
                )
        center = await session.scalar(
            select(ReliefCenter).where(ReliefCenter.name == "Sindh Demo Hub")
        )
        if center is None:
            center = ReliefCenter(
                name="Sindh Demo Hub",
                district="Sindh",
                address="Development data — District Operations Complex",
                is_operational=True,
            )
            session.add(center)
            await session.flush()
            categories = ("Food", "Water", "Shelter", "Medical", "Evacuation")
            session.add_all(
                [ServiceCapability(center_id=center.id, category=item) for item in categories]
            )
            session.add_all(
                [
                    InventoryItem(
                        center_id=center.id,
                        category=item,
                        available_quantity=100,
                        reserved_quantity=0,
                    )
                    for item in categories
                ]
            )
            session.add(
                FieldTeam(
                    center_id=center.id,
                    name="Sindh Response Team Alpha",
                    status=TeamStatus.AVAILABLE,
                    capacity=5,
                )
            )
        await session.commit()
        print("Seeded development users and synthetic resource data")


if __name__ == "__main__":
    asyncio.run(seed())
