import json
from pathlib import Path

import httpx

from config import get_settings
from models import TicketAnalysis, WebhookResult


def _load_routing_config() -> dict:
    settings = get_settings()
    path = Path(settings.routing_config_path)
    with open(path, "r") as f:
        return json.load(f)


def _find_route(config: dict, category: str, severity: str) -> tuple[str, str]:
    """Returns (team, webhook_url) for the given category+severity."""
    for route in config["routes"]:
        if route["category"] == category and severity in route["severity"]:
            return route["team"], route["webhook_url"]
    return "unrouted", config["default_webhook"]


async def dispatch(
    analysis: TicketAnalysis,
    ticket_id: str,
    ticket_text: str,
) -> list[WebhookResult]:
    settings = get_settings()
    config = _load_routing_config()

    team, webhook_url = _find_route(
        config, analysis.category.value, analysis.severity.value
    )

    payload = {
        "ticket_id": ticket_id,
        "team": team,
        "category": analysis.category.value,
        "severity": analysis.severity.value,
        "summary": analysis.summary,
        "key_fields": analysis.key_fields,
        "ticket_text_preview": ticket_text[:500],
    }

    results = []
    async with httpx.AsyncClient(
        timeout=settings.webhook_timeout_seconds
    ) as client:
        try:
            resp = await client.post(
                webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            results.append(
                WebhookResult(
                    team=team,
                    webhook_url=webhook_url,
                    status_code=resp.status_code,
                    success=200 <= resp.status_code < 300,
                )
            )
        except httpx.TimeoutException:
            results.append(
                WebhookResult(
                    team=team,
                    webhook_url=webhook_url,
                    status_code=0,
                    success=False,
                    error="Webhook request timed out",
                )
            )
        except httpx.HTTPError as e:
            results.append(
                WebhookResult(
                    team=team,
                    webhook_url=webhook_url,
                    status_code=0,
                    success=False,
                    error=str(e),
                )
            )

    return results
