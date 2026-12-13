FROM python:3.13-slim-bookworm
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 MODEL_CACHE=/var/cache/model INGESTION_STATE_DIR=/var/lib/ingestion OMP_NUM_THREADS=2
COPY requirements.txt /tmp/ingestion-requirements.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu \
    && python -m pip install --no-cache-dir --only-binary=:all: -r /tmp/ingestion-requirements.txt pytest \
    && python -m pip check
COPY app services/ingestion_service/app
COPY tests services/ingestion_service/tests
CMD ["python", "-m", "uvicorn", "services.ingestion_service.app.main:app", "--host", "0.0.0.0", "--port", "8001"]
