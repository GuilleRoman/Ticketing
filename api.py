import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException

from config import get_settings
from llm import classify_ticket, draft_response
from models import TicketInput, TicketResponse

app = FastAPI(title="Ticket Processor", version="0.1.0")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/config/routing")
async def get_routing_config():
    settings = get_settings()
    path = Path(settings.routing_config_path)
    with open(path, "r") as f:
        return json.load(f)


@app.post("/tickets", response_model=TicketResponse)
async def process_ticket(ticket: TicketInput):
    ticket_id = f"TKT-{uuid4().hex[:8].upper()}"
    received_at = datetime.now(timezone.utc)

    try:
        analysis = await classify_ticket(ticket.text)
    except Exception as e:
        raise HTTPException(
            status_code=502, detail=f"LLM classification failed: {e}"
        )

    try:
        response_draft = await draft_response(ticket.text, analysis)
    except Exception as e:
        raise HTTPException(
            status_code=502, detail=f"LLM draft generation failed: {e}"
        )

    from router import dispatch

    routing_results = await dispatch(
        analysis=analysis,
        ticket_id=ticket_id,
        ticket_text=ticket.text,
    )

    return TicketResponse(
        ticket_id=ticket_id,
        received_at=received_at,
        analysis=analysis,
        response_draft=response_draft,
        routing=routing_results,
    )
