FROM python:3.13-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=10000

COPY deployment/render/requirements-cloud-lite.txt /app/requirements-cloud-lite.txt
RUN pip install --no-cache-dir -r /app/requirements-cloud-lite.txt

COPY backend/__init__.py /app/backend/__init__.py
COPY backend/app/__init__.py /app/backend/app/__init__.py
COPY backend/app/system /app/backend/app/system
COPY backend/cloud_lite /app/backend/cloud_lite

RUN useradd --create-home --shell /usr/sbin/nologin sympakin
USER sympakin

EXPOSE 10000
CMD ["sh", "-c", "uvicorn backend.cloud_lite.app:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --no-access-log"]
