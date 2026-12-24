FROM python:3.12-slim
RUN pip install --no-cache-dir flask pytest
RUN useradd -m runner
USER runner
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 DB_PATH=/tmp/app.db
