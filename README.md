# AI Quoting Engine

Professional quote generation for UK tradespeople. Built by a heating engineer.

## Quick Start

```bash
cd /Users/terrywhite/quote-engine

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your OpenAI API key and Stripe keys

# Run the app
python main.py
# App runs at http://localhost:8000
```

## Features

- AI-powered quote generation with diagnostic questions
- Professional PDF quotes with company branding
- Customer management
- Quote tracking (draft → sent → viewed → accepted/declined)
- Follow-up reminders
- Stripe subscriptions (£99/mo Basic, £149/mo Pro)
- 14-day free trial

## Tech Stack

- Backend: FastAPI (Python)
- Database: SQLite
- AI: OpenAI GPT-4o-mini
- PDF: ReportLab
- Payments: Stripe
- Frontend: Vanilla HTML/CSS/JS (Jinja2 templates)

## Environment Variables

See `.env.example`:
- `OPENAI_API_KEY` — required for AI quote generation
- `STRIPE_SECRET_KEY` — Stripe secret key
- `STRIPE_PUBLISHABLE_KEY` — Stripe publishable key
- `STRIPE_PRICE_ID_BASIC` — Stripe price ID for Basic plan
- `STRIPE_PRICE_ID_PRO` — Stripe price ID for Pro plan
- `STRIPE_WEBHOOK_SECRET` — Stripe webhook signing secret
- `JWT_SECRET` — random string for JWT tokens
- `BASE_URL` — app base URL (default: http://localhost:8000)
