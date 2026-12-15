FROM python:3.13-slim-bookworm AS service
WORKDIR /srv
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY app app
CMD ["python","-m","uvicorn","app.main:app","--host","0.0.0.0","--port","8003"]

FROM service AS tests
RUN python -m pip install --no-cache-dir pytest==9.2.0
COPY tests tests
CMD ["python","-m","pytest","-q","tests"]
