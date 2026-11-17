# tto runtime image. Build: make image. The venv is installed from uv.lock (no unpinned resolution),
# non-editable, with no dev dependencies, so the image holds only what tto runs.
FROM python:3.13-slim AS build
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
RUN pip install --no-cache-dir uv==0.13.0
# Built at the path it runs from: a venv's console scripts hold absolute shebangs.
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
COPY src ./src
RUN uv sync --frozen --no-dev --no-editable --python /usr/local/bin/python

FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/app/.venv/bin:$PATH" \
    HOME=/tmp \
    PORT=8080 \
    TTO_CONFIG=/etc/tto/gates.yaml
COPY --from=build /app/.venv /app/.venv
# uid 10001 matches the pod securityContext (runAsNonRoot).
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin tto
USER 10001
EXPOSE 8080
# The access log format omits the query string: the tap page URL carries uid and cmac.
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT} --workers 2 --worker-tmp-dir /tmp --access-logfile - --access-logformat '%(h)s \"%(m)s %(U)s\" %(s)s %(b)s %(L)s' 'tto.app:create_app()'"]
