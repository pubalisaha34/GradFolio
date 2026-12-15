# GradFolio API image
FROM python:3.13-slim

# Print logs straight away and do not write .pyc files.
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1

WORKDIR /app

COPY requirements.txt requirements-ml.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Optional sentence-embedding model support for job matching (CPU-only PyTorch, ~200 MB
# download). Build with `--build-arg INSTALL_ML=false` to skip it; matching then uses its
# built-in fallback. If the install fails (e.g. no network), the build still succeeds.
ARG INSTALL_ML=true
RUN if [ "$INSTALL_ML" = "true" ]; then \
      pip install --no-cache-dir -r requirements-ml.txt \
      || echo "WARNING: ML extras not installed; job matching will use the word-overlap fallback"; \
    fi

COPY . .

EXPOSE 8000

# Bring the database schema up to date, then start the API.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
