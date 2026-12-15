ARG PYTHON_RUNTIME=python:3.13-slim-bookworm
FROM ${PYTHON_RUNTIME} AS runtime
FROM python:3.13-slim-bookworm
COPY --from=runtime /usr/local /usr/local
WORKDIR /srv
ENV PYTHONUNBUFFERED=1 MODEL_CACHE=/var/cache/model OMP_NUM_THREADS=2 HF_HUB_OFFLINE=1
COPY requirements.txt .
RUN python -m pip install --no-cache-dir --only-binary=:all: --index-url https://download.pytorch.org/whl/cpu torch==2.9.1 \
    && python -m pip install --no-cache-dir --only-binary=:all: -r requirements.txt pytest && python -m pip check
COPY app services/retrieval_service/app
COPY tests services/retrieval_service/tests
CMD ["python","-m","uvicorn","services.retrieval_service.app.main:app","--host","0.0.0.0","--port","8002"]
