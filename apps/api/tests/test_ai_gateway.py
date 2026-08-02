import pytest

from app.ai_gateway import MockAIProvider


@pytest.mark.asyncio
async def test_mock_provider_needs_no_credentials():
    provider = MockAIProvider()
    assert await provider.health_check() is True
    assert await provider.translate("help", "ur") == "help"
    assert await provider.embed("help") == await provider.embed("help")
