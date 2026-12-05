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
COPY services/discovery_contracts.py services/discovery_contracts.py
COPY services/evidence_urls.py services/evidence_urls.py
COPY services/critic services/critic
COPY services/ideation services/ideation
USER 10001
EXPOSE 8000
CMD ["uvicorn", "services.ideation.main:app", "--host", "0.0.0.0", "--port", "8000"]
