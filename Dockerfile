FROM python:3.12-slim

# Geen .pyc-bestanden, logs meteen tonen
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Eerst enkel de requirements kopiëren: zo hergebruikt Docker deze laag (cache)
# zolang requirements.txt niet wijzigt, ook als de code wel wijzigt.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY scripts ./scripts
COPY data/processed ./data/processed

# Niet als root draaien
RUN useradd --create-home appuser
USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
