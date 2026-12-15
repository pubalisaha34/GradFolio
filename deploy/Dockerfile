# GradFolio in ONE container, for free online hosting (see DEPLOY.md).
#
# Inside the container:
#   * the Next.js web app listens on $PORT (the port the hosting service gives us), and
#   * the FastAPI backend listens on 127.0.0.1:8000, reachable only from inside.
# The browser only ever talks to the web app, which forwards /api/... to the backend,
# so there is a single public address and no CORS setup.
#
# Build from the repository root:
#   docker build -f deploy/Dockerfile -t gradfolio .
#
# Build arguments:
#   INSTALL_ML=false (default)  job matching uses the built-in word-overlap method. Needed on
#                               512 MB free plans: PyTorch + the MiniLM model need ~1 GB of RAM.
#   INSTALL_ML=true             installs CPU PyTorch + Sentence Transformers and downloads the
#                               all-MiniLM-L6-v2 model into the image (needs a 2 GB+ plan).

# --- 1. Build the web app ---------------------------------------------------
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
# The backend address used by the /api forwarding in next.config.ts (fixed at build time).
ENV BACKEND_URL=http://127.0.0.1:8000 NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# --- 2. Runtime: Python for the API, plus Node.js to serve the web app -----------
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 \
    NODE_ENV=production NEXT_TELEMETRY_DISABLED=1

# Node.js runtime only (no npm needed), taken from the official image.
COPY --from=web /usr/local/bin/node /usr/local/bin/node

WORKDIR /app/backend
COPY backend/requirements.txt backend/requirements-ml.txt ./
RUN pip install -r requirements.txt

ARG INSTALL_ML=false
ENV HF_HOME=/app/.cache/huggingface
RUN if [ "$INSTALL_ML" = "true" ]; then \
      pip install -r requirements-ml.txt && \
      python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2')"; \
    fi

COPY backend/ ./
COPY --from=web /web/.next/standalone /app/frontend
COPY --from=web /web/.next/static /app/frontend/.next/static
COPY --from=web /web/public /app/frontend/public
COPY deploy/start.sh /app/start.sh

# Safe defaults for hosting. Secrets (DATABASE_URL, JWT_SECRET_KEY) are NOT here:
# they are set in the hosting service's dashboard.
ENV ENVIRONMENT=production \
    STORAGE_BACKEND=database \
    SEMANTIC_BACKEND=auto \
    SEED_DEMO_DATA=true \
    PORT=10000

# Run as an ordinary user, not root.
RUN useradd --create-home --uid 1000 gradfolio && chown -R gradfolio /app
USER gradfolio

EXPOSE 10000
CMD ["bash", "/app/start.sh"]
