import asyncio
import json
import re

from openai import AsyncOpenAI

from config import get_settings
from models import ResponseDraft, TicketAnalysis

MAX_RETRIES = 5
RETRY_DELAY_SECONDS = 10

_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        settings = get_settings()
        _client = AsyncOpenAI(
            api_key=settings.openrouter_api_key,
            base_url=settings.openrouter_base_url,
        )
    return _client


CLASSIFY_SYSTEM_PROMPT = """\
You are a ticket classification system. Analyze the support ticket and extract structured information.

Return ONLY a JSON object with exactly these fields:
- "category": one of "bug", "feature_request", "security", "infrastructure", "support"
- "severity": one of "CRITICAL", "ERROR", "WARNING", "INFO", "FEATURE_REQUEST"
- "summary": a concise one-paragraph summary of the issue
- "key_fields": an object containing relevant extracted fields such as:
  - For bugs: affected_system, steps_to_reproduce, error_message, user_impact
  - For security: vulnerability_type, affected_component, exposure_scope
  - For infrastructure: service_name, region, error_codes
  - For feature_request: proposed_feature, business_justification, affected_users
  - For support: user_id, product_area, question_type

Severity guidelines:
- CRITICAL: Production down, data loss, security breach in progress, all users affected
- ERROR: Significant functionality broken, many users affected, no workaround
- WARNING: Functionality degraded, workaround exists, limited user impact
- INFO: Minor issue, cosmetic, documentation question
- FEATURE_REQUEST: New capability request, enhancement suggestion

Return ONLY valid JSON. No markdown, no explanation."""


DRAFT_SYSTEM_PROMPT = """\
You are a customer communication specialist. Generate a response draft for a support ticket.

You will receive:
1. The original ticket text
2. The analysis (category, severity, summary)

Tone guidelines by severity:
- CRITICAL: Urgent, empathetic, action-oriented. Acknowledge impact immediately. Provide clear next steps and escalation commitment. Keep it short.
- ERROR: Professional, concerned, solution-focused. Acknowledge the problem, outline investigation plan.
- WARNING: Helpful, informative. Acknowledge the issue, provide workaround if apparent, set expectations.
- INFO: Friendly, thorough. Answer the question or acknowledge the minor issue.
- FEATURE_REQUEST: Professional, forward-looking, appreciative. Thank them for the suggestion, explain the evaluation process.

Return ONLY a JSON object with exactly these fields:
- "subject": a short email subject line (max 80 chars)
- "body": the full response text (use plain text, not markdown)
- "tone": a 2-3 word description of the tone used (e.g. "urgent-empathetic", "professional-forward-looking")

Return ONLY valid JSON. No markdown wrapping, no explanation."""


def _extract_json(raw: str) -> dict:
    """Extract JSON from LLM output, stripping reasoning tags and markdown fences."""
    # Strip <think>...</think> blocks (reasoning models like DeepSeek R1)
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    # Strip markdown code fences
    match = re.search(r"```(?:json)?\s*(.*?)```", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(1).strip()
    return json.loads(cleaned)


async def _chat(messages: list[dict], max_tokens: int) -> str:
    """Send a chat completion request with retry on transient errors."""
    settings = get_settings()
    client = _get_client()

    last_error = None
    for attempt in range(MAX_RETRIES):
        try:
            response = await client.chat.completions.create(
                model=settings.llm_model,
                max_tokens=max_tokens,
                messages=messages,
            )
            return response.choices[0].message.content
        except Exception as e:
            last_error = e
            error_str = str(e).lower()
            if "rate" in error_str or "429" in error_str or "temporarily" in error_str:
                await asyncio.sleep(RETRY_DELAY_SECONDS * (attempt + 1))
                continue
            raise
    raise last_error


async def classify_ticket(text: str) -> TicketAnalysis:
    settings = get_settings()

    raw = await _chat(
        messages=[
            {"role": "user", "content": f"{CLASSIFY_SYSTEM_PROMPT}\n\n---\n\nTICKET:\n{text}"},
        ],
        max_tokens=settings.max_tokens_classify,
    )

    data = _extract_json(raw)
    return TicketAnalysis(**data)


async def draft_response(text: str, analysis: TicketAnalysis) -> ResponseDraft:
    settings = get_settings()

    user_content = (
        f"{DRAFT_SYSTEM_PROMPT}\n\n---\n\n"
        f"ORIGINAL TICKET:\n{text}\n\n"
        f"ANALYSIS:\n"
        f"Category: {analysis.category.value}\n"
        f"Severity: {analysis.severity.value}\n"
        f"Summary: {analysis.summary}\n"
        f"Key fields: {json.dumps(analysis.key_fields)}"
    )

    raw = await _chat(
        messages=[
            {"role": "user", "content": user_content},
        ],
        max_tokens=settings.max_tokens_draft,
    )

    data = _extract_json(raw)
    return ResponseDraft(**data)
