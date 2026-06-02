FROM python:3.11-slim

WORKDIR /app

# Framework + project sources
COPY framework ./framework
COPY project ./project

# Python sees ``framework/app`` as ``app`` and ``project`` at top level so
# imports like ``from app.workflows.pipeline import ...`` and
# ``from project.api.routes... import ...`` resolve.
ENV PYTHONPATH=/app/framework:/app

RUN pip install --no-cache-dir \
    fastapi>=0.115 \
    httpx>=0.27 \
    pydantic>=2.0 \
    pypdf>=5.0 \
    python-multipart>=0.0.9 \
    uvicorn>=0.30

EXPOSE 8001

CMD ["uvicorn", "project.main:app", "--host", "0.0.0.0", "--port", "8001"]
