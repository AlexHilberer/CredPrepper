FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DEBUG=0
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ .
COPY exam_questions/ /data/
CMD ["sh", "-c", "python manage.py import_exams /data && python manage.py migrate_asset_urls"]
