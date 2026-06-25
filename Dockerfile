FROM python:3.12-slim

WORKDIR /app

# Install Node.js & npm (Required for Node-based MCP servers)
RUN apt-get update && \
    apt-get install -y --no-install-recommends nodejs npm curl && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Create non-root user early so we can own /app
RUN useradd --create-home appuser && chown appuser:appuser /app

# Configure a writable global npm cache directory for our non-root user
# Without this, npx will crash when trying to install @modelcontextprotocol/server-slack
RUN mkdir -p /home/appuser/.npm && chown -R appuser:appuser /home/appuser/.npm

# Install uv (fast Python package manager)
RUN pip install uv

# Copy dependency files first (Docker layer caching)
COPY --chown=appuser:appuser pyproject.toml .
COPY --chown=appuser:appuser uv.lock* .

# Switch to non-root user before installing deps (so .venv is owned by appuser)
USER appuser

# Install dependencies (production only)
RUN uv sync --frozen --no-dev

# Copy application code
COPY --chown=appuser:appuser app/ app/

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# Run uvicorn directly from venv (avoids uv re-syncing at runtime)
CMD [".venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
