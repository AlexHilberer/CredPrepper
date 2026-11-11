FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONNOUSERSITE=1 DEBUG=0 BACKEND_PATH=/app/backend
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils libltdl7 libkrb5-3 libgssapi-krb5-2 unixodbc && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements.txt
COPY agents/import_agent/requirements.txt agent-requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt -r agent-requirements.txt
COPY backend/ backend/
COPY agents/import_agent/main.py main.py
EXPOSE 8088
CMD ["python", "main.py"]
