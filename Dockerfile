FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN pip install --no-cache-dir uv && useradd --create-home app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --extra ocr
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/venti-browsers
RUN .venv/bin/playwright install --with-deps chromium && chmod -R a+rX /opt/venti-browsers
COPY --chown=app:app . .
RUN mkdir -p /app/staticfiles /app/.runtime/paddle && chown -R app:app /app
USER app
ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
CMD ["sh", "scripts/container-web.sh"]
