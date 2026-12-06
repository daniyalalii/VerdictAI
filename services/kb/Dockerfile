FROM python:3.12.13-slim-trixie AS build
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt 'psycopg[binary]==3.2.10'

FROM python:3.12.13-slim-trixie
RUN apt-get update && apt-get upgrade -y && apt-get dist-clean
RUN useradd --uid 10001 --create-home app && install -d -o app -g app /app/var
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /install /usr/local
COPY services/__init__.py services/__init__.py
COPY services/contracts.py services/contracts.py
COPY services/discovery_contracts.py services/discovery_contracts.py
COPY services/evidence_urls.py services/evidence_urls.py
COPY services/profile services/profile
COPY services/kb services/kb
USER 10001
EXPOSE 8000
CMD ["uvicorn", "services.kb.main:app", "--host", "0.0.0.0", "--port", "8000"]
