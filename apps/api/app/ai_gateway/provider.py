from typing import Protocol


class AIProvider(Protocol):
    async def transcribe(self, audio: bytes) -> str: ...
    async def extract_case(self, text: str, locale: str) -> dict[str, object]: ...
    async def embed(self, text: str) -> list[float]: ...
    async def translate(self, text: str, target_locale: str) -> str: ...
    async def health_check(self) -> bool: ...


class MockAIProvider:
    """Deterministic adapter for contract testing; Phase 1 does not call it operationally."""

    async def transcribe(self, audio: bytes) -> str:
        return "mock transcript"

    async def extract_case(self, text: str, locale: str) -> dict[str, object]:
        return {"text": text, "locale": locale, "provider": "mock"}

    async def embed(self, text: str) -> list[float]:
        return [float(len(text) % 7), 1.0]

    async def translate(self, text: str, target_locale: str) -> str:
        return text

    async def health_check(self) -> bool:
        return True
