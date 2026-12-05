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
COPY config config
COPY rubrics rubrics
COPY prompts prompts
COPY services services
COPY eval eval
COPY jobs/__init__.py jobs/__init__.py
COPY jobs/evaluation jobs/evaluation
USER 10001
ENTRYPOINT ["python", "-m", "jobs.evaluation.main"]
