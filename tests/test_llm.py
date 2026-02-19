import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from models import Category, Severity


def _mock_openai_response(data: dict | str) -> MagicMock:
    """Create a mock OpenAI-style chat completion response."""
    text = data if isinstance(data, str) else json.dumps(data)
    mock_message = MagicMock()
    mock_message.content = text
    mock_choice = MagicMock()
    mock_choice.message = mock_message
    mock_response = MagicMock()
    mock_response.choices = [mock_choice]
    return mock_response


def _patch_llm_client(*responses):
    """Patch _get_client to return a mock OpenAI client with canned responses."""
    mock_client = MagicMock()
    if len(responses) > 1:
        mock_client.chat.completions.create = AsyncMock(side_effect=list(responses))
    else:
        mock_client.chat.completions.create = AsyncMock(return_value=responses[0])
    return patch("llm._get_client", return_value=mock_client)


@pytest.mark.asyncio
async def test_classify_ticket_bug():
    response = _mock_openai_response({
        "category": "bug",
        "severity": "ERROR",
        "summary": "Login page returns 500 error",
        "key_fields": {
            "affected_system": "authentication",
            "error_message": "500 Internal Server Error",
        },
    })

    with _patch_llm_client(response):
        from llm import classify_ticket
        result = await classify_ticket("Users cannot log in. The page shows 500 error.")

    assert result.category == Category.BUG
    assert result.severity == Severity.ERROR
    assert "authentication" in result.key_fields["affected_system"]


@pytest.mark.asyncio
async def test_classify_ticket_feature_request():
    response = _mock_openai_response({
        "category": "feature_request",
        "severity": "FEATURE_REQUEST",
        "summary": "User wants dark mode support",
        "key_fields": {
            "proposed_feature": "dark mode",
            "business_justification": "improve accessibility",
        },
    })

    with _patch_llm_client(response):
        from llm import classify_ticket
        result = await classify_ticket(
            "It would be great if you could add dark mode to the application"
        )

    assert result.category == Category.FEATURE_REQUEST
    assert result.severity == Severity.FEATURE_REQUEST


@pytest.mark.asyncio
async def test_classify_ticket_security():
    response = _mock_openai_response({
        "category": "security",
        "severity": "CRITICAL",
        "summary": "SQL injection vulnerability found",
        "key_fields": {
            "vulnerability_type": "SQL injection",
            "affected_component": "user search",
        },
    })

    with _patch_llm_client(response):
        from llm import classify_ticket
        result = await classify_ticket(
            "Found SQL injection in the user search endpoint"
        )

    assert result.category == Category.SECURITY
    assert result.severity == Severity.CRITICAL


@pytest.mark.asyncio
async def test_draft_response():
    from models import TicketAnalysis

    analysis = TicketAnalysis(
        category=Category.BUG,
        severity=Severity.CRITICAL,
        summary="Production database is down",
        key_fields={"affected_system": "postgres"},
    )

    response = _mock_openai_response({
        "subject": "Urgent: Production Database Outage - We're On It",
        "body": "We understand the severity of this situation and our team is actively working to restore the database.",
        "tone": "urgent-empathetic",
    })

    with _patch_llm_client(response):
        from llm import draft_response
        result = await draft_response("Database is completely down!", analysis)

    assert result.tone == "urgent-empathetic"
    assert "Urgent" in result.subject
    assert len(result.body) > 0


@pytest.mark.asyncio
async def test_classify_ticket_invalid_json():
    response = _mock_openai_response("This is not valid JSON")

    with _patch_llm_client(response):
        from llm import classify_ticket
        with pytest.raises(json.JSONDecodeError):
            await classify_ticket("Some ticket text that is long enough")
