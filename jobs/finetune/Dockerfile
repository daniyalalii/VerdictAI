FROM python:3.12.13-slim-trixie AS build
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12.13-slim-trixie AS tooling
RUN apt-get update && apt-get upgrade -y && apt-get dist-clean
RUN useradd --uid 10001 --create-home app
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=build /install /usr/local
COPY services services
COPY rubrics rubrics
COPY prompts prompts
COPY jobs/__init__.py jobs/__init__.py
COPY jobs/finetune jobs/finetune
USER 10001
CMD ["python", "-m", "jobs.finetune.data", "--help"]

FROM tooling AS gpu-trainer
USER root
RUN pip install --no-cache-dir -r jobs/finetune/requirements-train.txt
USER 10001
ENTRYPOINT ["python", "-m", "jobs.finetune.train"]
CMD ["--help"]

FROM tooling AS offline-tools
