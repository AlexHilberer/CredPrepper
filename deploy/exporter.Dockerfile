FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        texlive-luatex texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended \
        fonts-inter fonts-jetbrains-mono fonts-dejavu-core pandoc \
    && rm -rf /var/lib/apt/lists/* \
    && luaotfload-tool --update
WORKDIR /app
COPY exporter/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY exporter/ .
CMD ["python", "-m", "app.worker", "--once"]
