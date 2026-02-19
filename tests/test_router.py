import httpx
import pytest
import respx

from models import Category, Severity, TicketAnalysis
from router import _find_route, dispatch


class TestFindRoute:
    def setup_method(self):
        self.config = {
            "default_webhook": "https://hooks.example.com/default",
            "routes": [
                {
                    "category": "bug",
                    "severity": ["CRITICAL"],
                    "team": "oncall-engineering",
                    "webhook_url": "https://hooks.example.com/oncall",
                },
                {
                    "category": "bug",
                    "severity": ["ERROR", "WARNING", "INFO"],
                    "team": "engineering-triage",
                    "webhook_url": "https://hooks.example.com/eng-triage",
                },
                {
                    "category": "security",
                    "severity": ["CRITICAL", "ERROR"],
                    "team": "security-ops",
                    "webhook_url": "https://hooks.example.com/security-ops",
                },
            ],
        }

    def test_critical_bug_routes_to_oncall(self):
        team, url = _find_route(self.config, "bug", "CRITICAL")
        assert team == "oncall-engineering"
        assert url == "https://hooks.example.com/oncall"

    def test_error_bug_routes_to_triage(self):
        team, url = _find_route(self.config, "bug", "ERROR")
        assert team == "engineering-triage"
        assert url == "https://hooks.example.com/eng-triage"

    def test_critical_security_routes_to_security_ops(self):
        team, url = _find_route(self.config, "security", "CRITICAL")
        assert team == "security-ops"

    def test_unmatched_routes_to_default(self):
        team, url = _find_route(self.config, "unknown_category", "INFO")
        assert team == "unrouted"
        assert url == "https://hooks.example.com/default"


@pytest.mark.asyncio
@respx.mock
async def test_dispatch_success():
    respx.post("https://hooks.example.com/oncall").mock(
        return_value=httpx.Response(200)
    )

    analysis = TicketAnalysis(
        category=Category.BUG,
        severity=Severity.CRITICAL,
        summary="Database down",
        key_fields={"affected_system": "postgres"},
    )

    results = await dispatch(analysis, "TKT-TEST0001", "Database is down in production")

    assert len(results) == 1
    assert results[0].team == "oncall-engineering"
    assert results[0].success is True
    assert results[0].status_code == 200


@pytest.mark.asyncio
@respx.mock
async def test_dispatch_webhook_failure():
    respx.post("https://hooks.example.com/eng-triage").mock(
        return_value=httpx.Response(500)
    )

    analysis = TicketAnalysis(
        category=Category.BUG,
        severity=Severity.ERROR,
        summary="Login broken",
        key_fields={},
    )

    results = await dispatch(analysis, "TKT-TEST0002", "Users can't log in")

    assert len(results) == 1
    assert results[0].success is False
    assert results[0].status_code == 500


@pytest.mark.asyncio
@respx.mock
async def test_dispatch_webhook_timeout():
    respx.post("https://hooks.example.com/oncall").mock(
        side_effect=httpx.ConnectTimeout("Connection timed out")
    )

    analysis = TicketAnalysis(
        category=Category.BUG,
        severity=Severity.CRITICAL,
        summary="Outage",
        key_fields={},
    )

    results = await dispatch(analysis, "TKT-TEST0003", "Everything is down")

    assert len(results) == 1
    assert results[0].success is False
    assert results[0].error == "Webhook request timed out"
