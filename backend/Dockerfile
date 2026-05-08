FROM python:3.11-slim

WORKDIR /app

COPY backend/pyproject.toml ./pyproject.toml
COPY backend/app ./app
COPY backend/scripts ./scripts
COPY backend/vendor ./vendor
COPY project ./project

ENV PYTHONPATH=/app:/app/project

RUN pip install --no-cache-dir \
    fastapi>=0.115 \
    httpx>=0.27 \
    pydantic>=2.0 \
    pypdf>=5.0 \
    python-multipart>=0.0.9 \
    uvicorn>=0.30

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
