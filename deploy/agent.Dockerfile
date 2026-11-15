FROM python:3.12-slim
ARG AGENT=import_agent
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONNOUSERSITE=1 DEBUG=0 BACKEND_PATH=/app/backend
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements.txt
COPY agents/${AGENT}/requirements.txt agent-requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt -r agent-requirements.txt
COPY backend/ backend/
COPY agents/common/ common/
COPY agents/${AGENT}/ ./
EXPOSE 8088
CMD ["python", "main.py"]
