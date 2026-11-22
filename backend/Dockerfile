FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends poppler-utils && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt requirements-mcp.txt requirements-backup.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-mcp.txt -r requirements-backup.txt
COPY . .
EXPOSE 8000
CMD ["sh", "-c", "python manage.py ensure_storage && python manage.py ensure_users && (if ls /backups/certprepper-*.zip >/dev/null 2>&1; then python manage.py restore_start_backup /backups; else python manage.py upload_packages /data --auto-approve --no-match; fi || true) && python manage.py runserver 0.0.0.0:8000"]
