FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DEBUG=0
WORKDIR /app
COPY backend/requirements.txt backend/requirements-backup.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-backup.txt
COPY backend/ .
CMD ["python", "manage.py", "check"]
