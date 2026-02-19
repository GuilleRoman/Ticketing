# Ticket Processor

An AI-powered ticket processing system that receives plain-text support tickets, classifies them, generates tone-adapted response drafts, and routes them to the appropriate team via webhooks.

## What It Does

1. **Receives** a plain-text ticket (from email, CRM, or any source)
2. **Classifies** it using an LLM — extracts category, severity, key fields, and a summary
3. **Drafts a response** with language adapted to the severity (urgent for critical bugs, appreciative for feature requests)
4. **Routes** the ticket to the right team via webhook notification

## Quick Start (Docker)

> Requires: [Docker](https://docs.docker.com/get-docker/)

```bash
# 1. Clone the repo
git clone <repo-url> && cd ticket-processor

# 2. Create your .env file
cp .env.example .env

# 3. Add your OpenRouter API key (see "Getting an API Key" below)
#    Edit .env and set OPENROUTER_API_KEY=sk-or-...

# 4. Run
docker compose up --build
```

The API is now running at **http://localhost:8000**.

## Quick Start (Manual)

> Requires: Python 3.10+

```bash
# 1. Clone the repo
git clone <repo-url> && cd ticket-processor

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create your .env file
cp .env.example .env

# 4. Add your OpenRouter API key (see "Getting an API Key" below)
#    Edit .env and set OPENROUTER_API_KEY=sk-or-...

# 5. Run
python main.py
```

The API is now running at **http://localhost:8000**.

## Getting an API Key

This project uses [OpenRouter](https://openrouter.ai) which provides free access to LLMs.

1. Go to https://openrouter.ai and sign up (Google/GitHub login works)
2. Go to **Keys** in the dashboard
3. Create an API key
4. Paste it in your `.env` file as `OPENROUTER_API_KEY=sk-or-...`

No credit card required. The default model (`google/gemma-3-27b-it:free`) is completely free.

## Usage

### Process a Ticket

```bash
curl -X POST http://localhost:8000/tickets \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Our production database has been down for 30 minutes. All customer-facing services are returning 500 errors. The error is: FATAL: too many connections for role app_user."
  }'
```

**Response:**

```json
{
  "ticket_id": "TKT-A1B2C3D4",
  "received_at": "2026-02-19T15:30:00Z",
  "analysis": {
    "category": "infrastructure",
    "severity": "CRITICAL",
    "summary": "Production database is down causing 500 errors across all services due to connection limit exceeded.",
    "key_fields": {
      "service_name": "production database",
      "error_codes": ["500", "FATAL: too many connections for role app_user"]
    }
  },
  "response_draft": {
    "subject": "URGENT: Production Database Outage - Investigating",
    "body": "We understand your production database is down and customer-facing services are impacted. Our engineers are working to restore connectivity immediately. We will provide updates every 5 minutes until resolved.",
    "tone": "urgent-empathetic"
  },
  "routing": [
    {
      "team": "devops",
      "webhook_url": "https://hooks.example.com/devops",
      "status_code": 200,
      "success": true,
      "error": null
    }
  ]
}
```

### Other Endpoints

| Method | Path              | Description                          |
|--------|-------------------|--------------------------------------|
| GET    | `/health`         | Health check                         |
| GET    | `/config/routing` | View current team routing rules      |
| POST   | `/tickets`        | Process a ticket (main endpoint)     |

### Example Tickets to Try

**Critical bug:**
```json
{"text": "Users cannot log in since the last deployment. The login page returns a 500 error for all users. This is blocking all work."}
```

**Feature request:**
```json
{"text": "It would be great if we could export reports to PDF. Right now we can only export to CSV which doesn't include the charts. Several customers have asked for this."}
```

**Security issue:**
```json
{"text": "We found that the /api/users endpoint returns full user records including password hashes when accessed without authentication. This needs to be fixed immediately."}
```

**Support question:**
```json
{"text": "Hi, I'm trying to set up SSO with our Okta instance but I can't find the SAML configuration page in the admin panel. Can you point me in the right direction?"}
```

## Categories and Severity

### Categories
| Category           | Description                                |
|--------------------|--------------------------------------------|
| `bug`              | Something is broken                        |
| `feature_request`  | New capability or enhancement              |
| `security`         | Vulnerability, breach, or access issue     |
| `infrastructure`   | Server, database, network, deployment      |
| `support`          | Questions, how-to, account issues          |

### Severity Levels
| Severity           | Criteria                                             |
|--------------------|------------------------------------------------------|
| `CRITICAL`         | Production down, data loss, security breach, all users affected |
| `ERROR`            | Significant breakage, many users affected, no workaround |
| `WARNING`          | Degraded functionality, workaround exists            |
| `INFO`             | Minor issue, cosmetic, documentation question        |
| `FEATURE_REQUEST`  | New capability suggestion                            |

### Response Tone by Severity
| Severity           | Tone                              |
|--------------------|-----------------------------------|
| `CRITICAL`         | Urgent, empathetic, action-oriented |
| `ERROR`            | Professional, concerned, solution-focused |
| `WARNING`          | Helpful, informative              |
| `INFO`             | Friendly, thorough                |
| `FEATURE_REQUEST`  | Professional, forward-looking, appreciative |

## Team Routing

Tickets are routed to teams based on category + severity. Edit `routing_config.json` to customize:

| Category         | Severity              | Team                  |
|------------------|-----------------------|-----------------------|
| security         | CRITICAL, ERROR       | security-ops          |
| security         | WARNING, INFO         | security-review       |
| bug              | CRITICAL              | oncall-engineering    |
| bug              | ERROR, WARNING, INFO  | engineering-triage    |
| infrastructure   | CRITICAL, ERROR       | devops                |
| infrastructure   | WARNING, INFO         | platform-team         |
| feature_request  | any                   | product               |
| support          | CRITICAL, ERROR       | support-escalation    |
| support          | WARNING, INFO         | support-general       |

To receive webhook notifications, replace the example URLs in `routing_config.json` with your actual webhook endpoints (Slack, Teams, custom service, etc.). For testing, use https://webhook.site to get a temporary URL.

## Running Tests

```bash
# All tests (no API key needed — LLM calls are mocked)
pytest tests/ -v
```

## Configuration

All settings are in `.env`:

| Variable                 | Default                                   | Description                    |
|--------------------------|-------------------------------------------|--------------------------------|
| `OPENROUTER_API_KEY`     | *(required)*                              | Your OpenRouter API key        |
| `LLM_MODEL`             | `google/gemma-3-27b-it:free`              | Model ID on OpenRouter         |
| `MAX_TOKENS_CLASSIFY`    | `1024`                                    | Max tokens for classification  |
| `MAX_TOKENS_DRAFT`       | `2048`                                    | Max tokens for response draft  |
| `ROUTING_CONFIG_PATH`    | `routing_config.json`                     | Path to routing rules file     |
| `WEBHOOK_TIMEOUT_SECONDS`| `10`                                      | Webhook request timeout        |

## Project Structure

```
ticket-processor/
├── api.py                 # FastAPI routes (POST /tickets, GET /health)
├── llm.py                 # LLM integration (classify + draft response)
├── models.py              # Pydantic data models and enums
├── config.py              # Settings via pydantic-settings
├── router.py              # Webhook dispatch logic
├── routing_config.json    # Team routing rules
├── main.py                # Uvicorn entry point
├── requirements.txt       # Python dependencies
├── Dockerfile             # Container image
├── docker-compose.yml     # One-command startup
├── .env.example           # Environment template
└── tests/                 # Test suite (29 tests)
    ├── test_models.py
    ├── test_llm.py
    ├── test_router.py
    └── test_api.py
```
