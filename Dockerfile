
# Python 3.12 lightweight base image
FROM python:3.12-slim

# Prevent Python from writing .pyc files
ENV PYTHONDONTWRITEBYTECODE=1

# Display Python logs immediately
ENV PYTHONUNBUFFERED=1

# Set application working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Create a non-root application user
RUN useradd --create-home appuser

# Copy application code
COPY --chown=appuser:appuser . .

# Run application as non-root user
USER appuser

# Default command; Docker Compose overrides
# this for producer, consumer and dashboard
CMD ["python", "--version"]
