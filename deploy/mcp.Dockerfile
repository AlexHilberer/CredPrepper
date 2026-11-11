FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DEBUG=0
WORKDIR /app
COPY backend/requirements.txt backend/requirements-mcp.txt ./
RUN apt-get update && apt-get install -y --no-install-recommends libltdl7 libkrb5-3 libgssapi-krb5-2 unixodbc && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir -r requirements.txt -r requirements-mcp.txt
COPY backend/ .
EXPOSE 8001
CMD ["uvicorn", "mcp_server.asgi:application", "--host", "0.0.0.0", "--port", "8001"]
