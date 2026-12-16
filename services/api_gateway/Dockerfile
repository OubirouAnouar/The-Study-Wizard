FROM python:3.13-slim-bookworm
WORKDIR /srv
COPY requirements.txt /tmp/gateway-requirements.txt
RUN python -m pip install --no-cache-dir -r /tmp/gateway-requirements.txt
COPY app services/api_gateway/app
COPY alembic.ini services/api_gateway/alembic.ini
COPY migrations services/api_gateway/migrations
CMD ["sh", "-ec", "python -m alembic -c services/api_gateway/alembic.ini upgrade head && exec python -m uvicorn services.api_gateway.app.main:app --host 0.0.0.0 --port 8000"]
