FROM python:3.12-alpine
LABEL authors="Davide Crucitti"

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apk update \
 && apk add --no-cache openjdk21-jre

WORKDIR /app

COPY pyproject.toml .
COPY scripts/ ./scripts/
COPY src/ ./src/

RUN pip install --upgrade pip \
 && pip install .

RUN python src/manage.py collectstatic --noinput || true \
    && python scripts/run_biorad_spider.py

WORKDIR /app/src
EXPOSE 5000
ENV DB_PATH=/app/panels.db

CMD ["gunicorn", "-b", "0.0.0.0:5000", "irregulab_django.wsgi:application"]

