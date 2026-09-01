import pytest
import asyncio
from security.rate_limiter import RateLimiter
from security.interfaces import BruteForceConfig, RateLimitRule


@pytest.fixture
def rl():
    return RateLimiter(
        default_rate_limit=3,
        default_window_seconds=60,
        brute_force_config=BruteForceConfig(max_attempts=3, lockout_seconds=60),
    )


@pytest.mark.asyncio
class TestRateLimiting:
    async def test_allows_within_limit(self, rl):
        result = await rl.check_rate_limit("192.168.1.1")
        assert result.allowed

    async def test_blocks_over_limit(self, rl):
        for _ in range(3):
            await rl.check_rate_limit("192.168.1.1")
        result = await rl.check_rate_limit("192.168.1.1")
        assert not result.allowed

    async def test_different_ips_independent(self, rl):
        for _ in range(3):
            await rl.check_rate_limit("10.0.0.1")
        result = await rl.check_rate_limit("10.0.0.2")
        assert result.allowed


@pytest.mark.asyncio
class TestBruteForce:
    async def test_lockout_after_max_attempts(self, rl):
        for _ in range(3):
            await rl.record_failed_login("user1", "10.0.0.1")
        result = await rl.check_brute_force("user1")
        assert not result.allowed

    async def test_successful_login_resets(self, rl):
        await rl.record_failed_login("user1")
        await rl.record_successful_login("user1")
        result = await rl.check_brute_force("user1")
        assert result.allowed


@pytest.mark.asyncio
class TestCustomRules:
    async def test_custom_rule(self, rl):
        rule = RateLimitRule(name="api", max_requests=2, window_seconds=60)
        rl.add_rule(rule)
        await rl.check_rate_limit("key1", scope="api", rule_name="api")
        await rl.check_rate_limit("key1", scope="api", rule_name="api")
        result = await rl.check_rate_limit("key1", scope="api", rule_name="api")
        assert not result.allowed
