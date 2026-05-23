FROM python:3.13-slim

WORKDIR /app

# Create required directories
RUN mkdir -p /app/uploads /app/data

# Install only what's needed, skip heavy deps
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Minimal memory footprint — single worker, no reload
CMD uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --limit-concurrency 10 --timeout-keep-alive 5
