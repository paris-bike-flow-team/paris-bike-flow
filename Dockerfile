
# ============================================================
# PARIS BIKE FLOW — SHARED PYTHON DOCKER IMAGE
# ============================================================
#
# Purpose:
# Provide a consistent Python environment for local development
# and cloud deployment.
#
# Application components:
#   1. Producer          - Velib API -> RabbitMQ
#   2. Consumer          - RabbitMQ -> PostgreSQL
#   3. Historical loader - Parquet files -> PostgreSQL
#   4. Dashboard         - PostgreSQL -> Streamlit
#
# PostgreSQL and RabbitMQ use their own official Docker images.
#
# Each Python service uses this shared image but has a different
# startup command defined in docker-compose.yml or
# docker-compose.cloud.yml.
# ============================================================


# ------------------------------------------------------------
# 1. Base image
# ------------------------------------------------------------
# Use the lightweight official Python 3.12 image.
FROM python:3.12-slim


# ------------------------------------------------------------
# 2. Python environment settings
# ------------------------------------------------------------
# Prevent Python from generating unnecessary .pyc cache files.
ENV PYTHONDONTWRITEBYTECODE=1

# Display Python logs immediately instead of buffering output.
# Useful when viewing logs with docker compose logs.
ENV PYTHONUNBUFFERED=1


# ------------------------------------------------------------
# 3. Working directory
# ------------------------------------------------------------
# All application files will be located inside /app.
WORKDIR /app


# ------------------------------------------------------------
# 4. Install Python dependencies
# ------------------------------------------------------------
# Copy requirements.txt first to improve Docker layer caching.
# Docker can reuse the dependency installation layer when
# requirements.txt and preceding build layers remain unchanged.
COPY requirements.txt .

# Install all required Python libraries.
# --no-cache-dir avoids storing unnecessary pip download files.
RUN pip install --no-cache-dir -r requirements.txt


# ------------------------------------------------------------
# 5. Create a non-root user
# ------------------------------------------------------------
# Running the application as a non-root user reduces the risks
# associated with elevated privileges inside the container.
RUN useradd --create-home appuser


# ------------------------------------------------------------
# 6. Copy application source code
# ------------------------------------------------------------
# Copy the project files into /app.
# .dockerignore excludes secrets and unnecessary files.
#
# Give appuser ownership of the copied application files.
COPY --chown=appuser:appuser . .


# ------------------------------------------------------------
# 7. Switch to the non-root user
# ------------------------------------------------------------
USER appuser


# ------------------------------------------------------------
# 8. Default startup command
# ------------------------------------------------------------
# The default command reports the installed Python version.
#
# Docker Compose overrides it for each Python service:
#
# Producer:
#   python streaming/producer.py
#
# Consumer:
#   python streaming/consumer.py
#
# Historical loader:
#   Historical ingestion is implemented in ingest.py.
#   See the ingestion documentation for execution requirements.
#
# Dashboard:
#   streamlit run dashboard/app.py
#
# Cloud deployment uses module-based startup commands for
# the producer and consumer.
#
# See docs/DEPLOYMENT.md for deployment instructions and
# docs/ARCHITECTURE.md for service responsibilities.
CMD ["python", "--version"]
