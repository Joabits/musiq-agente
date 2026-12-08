# Imágenes de las dos APIs de Python. docker-compose.completo.yml las construye solo; a mano:
#   docker build --target api    -t musiq-api .
#   docker build --target agente -t musiq-agente .
# El modelo (models/model.joblib) no entra a la imagen: se monta al levantar el contenedor.

FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /app
RUN useradd --create-home --uid 1000 musiq

# --- API de predicción (primer parcial): modelo Naive Bayes, spaCy, cuentas e historial ---
FROM base AS api
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY params.yaml ./
COPY src ./src
COPY backend ./backend
USER musiq
EXPOSE 8000
# --proxy-headers: detrás de Caddy, la API ve la IP de la persona y no la del proxy.
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]

# --- Agente (parcial final): solo lo que usa, sin scikit-learn ni spaCy ---
FROM base AS agente
COPY requirements.txt .
# Las versiones salen del mismo requirements.txt, así no hay dos listas que mantener.
RUN grep -E '^(fastapi|uvicorn|python-dotenv|google-genai|httpx)[=[]' requirements.txt \
        > requirements-agente.txt \
    && pip install -r requirements-agente.txt
COPY agente ./agente
RUN mkdir -p agente/registros && chown musiq agente/registros
USER musiq
EXPOSE 8001
CMD ["uvicorn", "agente.api:app", "--host", "0.0.0.0", "--port", "8001", \
     "--proxy-headers", "--forwarded-allow-ips", "*"]
