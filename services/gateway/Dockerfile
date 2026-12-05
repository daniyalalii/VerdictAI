FROM python:3.12.13-slim-trixie AS build
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt 'psycopg[binary]==3.2.10' 'redis==8.1.0'

FROM python:3.12.13-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get dist-clean
RUN useradd --uid 10001 --create-home app
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /install /usr/local
COPY config/verdict-v1.json config/verdict-v1.json
COPY config/budgets-v1.json config/budgets-v1.json
COPY services/__init__.py services/__init__.py
COPY services/contracts.py services/contracts.py
COPY services/cache.py services/cache.py
COPY services/evidence_urls.py services/evidence_urls.py
COPY services/scoring_contracts.py services/scoring_contracts.py
COPY services/http_client.py services/http_client.py
COPY services/scout_contracts.py services/scout_contracts.py
COPY services/replay_contracts.py services/replay_contracts.py
COPY services/discovery_contracts.py services/discovery_contracts.py
COPY services/gateway services/gateway
COPY services/kb/*.py services/kb/
COPY services/profile services/profile
COPY services/orchestrator services/orchestrator
COPY services/critic/*.py services/critic/
COPY services/validators/*.py services/validators/
COPY services/analyst/*.py services/analyst/
COPY services/ideation/*.py services/ideation/
COPY services/verdict/*.py services/verdict/
USER 10001
EXPOSE 8000
CMD ["uvicorn", "services.gateway.main:app", "--host", "0.0.0.0", "--port", "8000"]
