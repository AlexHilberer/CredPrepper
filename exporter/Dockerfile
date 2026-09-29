FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        texlive-luatex texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended \
        fonts-inter fonts-jetbrains-mono fonts-dejavu-core pandoc poppler-utils \
    && rm -rf /var/lib/apt/lists/* \
    && luaotfload-tool --update
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-dev.txt
COPY . .
CMD ["python", "-m", "app.worker", "--forever"]
