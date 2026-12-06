FROM python:3.12.13-slim-trixie AS build
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12.13-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get dist-clean
RUN useradd --uid 10001 --create-home app
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /install /usr/local
COPY services/__init__.py services/__init__.py
COPY services/contracts.py services/contracts.py
COPY services/scout_contracts.py services/scout_contracts.py
COPY services/http_client.py services/http_client.py
COPY config/budgets-v1.json config/budgets-v1.json
COPY services/validators services/validators
COPY services/critic services/critic
COPY services/scoring_contracts.py services/scoring_contracts.py
COPY services/tools services/tools
USER 10001
EXPOSE 8000
CMD ["uvicorn", "services.tools.main:app", "--host", "0.0.0.0", "--port", "8000"]
