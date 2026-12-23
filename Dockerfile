# Credit Risk Studio - imagine pentru server local sau masina virtuala.
# Datele (data/synthetic/v2) si modelele (artifacts/models) NU se copiaza in imagine:
# se monteaza ca volume (vezi docker-compose.yml), ca imaginea sa ramana mica si datele sa nu fie duplicate.
FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    CRS_DATA_DIR=/app/data/synthetic/v2 \
    CRS_MODELS_DIR=/app/artifacts/models \
    CRS_APP_DB=/app/state/app.db

# libgomp1 este necesar pentru LightGBM si XGBoost (paralelizare OpenMP)
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt

COPY src ./src
COPY web ./web

# Utilizator fara drepturi de administrator
RUN useradd --create-home crs && mkdir -p /app/state && chown -R crs /app/state
USER crs

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"
CMD ["python", "-m", "uvicorn", "crs.api:app", "--app-dir", "src", "--host", "0.0.0.0", "--port", "8000"]
