import pytest
from pydantic import ValidationError

from models import (
    Category,
    ResponseDraft,
    Severity,
    TicketAnalysis,
    TicketInput,
    WebhookResult,
)


class TestTicketInput:
    def test_valid_input(self):
        t = TicketInput(text="This is a valid ticket with enough characters")
        assert t.text == "This is a valid ticket with enough characters"
        assert t.source is None
        assert t.metadata is None

    def test_valid_input_with_optional_fields(self):
        t = TicketInput(
            text="This is a valid ticket with enough characters",
            source="email",
            metadata={"sender": "user@test.com"},
        )
        assert t.source == "email"
        assert t.metadata["sender"] == "user@test.com"

    def test_text_too_short(self):
        with pytest.raises(ValidationError, match="String should have at least 10 characters"):
            TicketInput(text="short")

    def test_text_missing(self):
        with pytest.raises(ValidationError):
            TicketInput()


class TestTicketAnalysis:
    def test_valid_analysis(self):
        a = TicketAnalysis(
            category=Category.BUG,
            severity=Severity.CRITICAL,
            summary="Database is down",
            key_fields={"affected_system": "postgres"},
        )
        assert a.category == Category.BUG
        assert a.severity == Severity.CRITICAL
        assert a.key_fields["affected_system"] == "postgres"

    def test_invalid_category(self):
        with pytest.raises(ValidationError):
            TicketAnalysis(
                category="nonexistent",
                severity=Severity.ERROR,
                summary="Test",
            )

    def test_invalid_severity(self):
        with pytest.raises(ValidationError):
            TicketAnalysis(
                category=Category.BUG,
                severity="CATASTROPHIC",
                summary="Test",
            )

    def test_default_key_fields(self):
        a = TicketAnalysis(
            category=Category.SUPPORT,
            severity=Severity.INFO,
            summary="Question about billing",
        )
        assert a.key_fields == {}

    def test_from_dict_string_enums(self):
        """Simulates parsing LLM JSON output where enums are strings."""
        data = {
            "category": "bug",
            "severity": "ERROR",
            "summary": "Login fails",
            "key_fields": {"affected_system": "auth"},
        }
        a = TicketAnalysis(**data)
        assert a.category == Category.BUG
        assert a.severity == Severity.ERROR


class TestResponseDraft:
    def test_valid_draft(self):
        d = ResponseDraft(
            subject="Urgent: Database Outage",
            body="We are aware of the issue...",
            tone="urgent-empathetic",
        )
        assert d.subject == "Urgent: Database Outage"
        assert d.tone == "urgent-empathetic"


class TestWebhookResult:
    def test_success(self):
        r = WebhookResult(
            team="devops",
            webhook_url="https://hooks.example.com/devops",
            status_code=200,
            success=True,
        )
        assert r.success is True
        assert r.error is None

    def test_failure(self):
        r = WebhookResult(
            team="devops",
            webhook_url="https://hooks.example.com/devops",
            status_code=0,
            success=False,
            error="Connection refused",
        )
        assert r.success is False
        assert r.error == "Connection refused"
