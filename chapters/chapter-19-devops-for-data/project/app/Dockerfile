# syntax=docker/dockerfile:1
# Multi-stage build: build wheels in a full image, install them into a slim runtime image, run as non-root.

# ---------- stage 1: build ----------
FROM python:3.12-slim AS build
WORKDIR /src
COPY pyproject.toml ./
COPY src ./src
# Optional corporate-proxy CA (TLS-intercepting proxies): docker build --secret id=ca,src=/path/ca.pem ...
# Without the secret, pip uses the normal certificate store.
RUN --mount=type=cache,target=/root/.cache/pip \
    --mount=type=secret,id=ca,required=false \
    if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; \
    pip wheel --wheel-dir /wheels .

# ---------- stage 2: runtime ----------
FROM python:3.12-slim AS runtime
LABEL org.opencontainers.image.title="foodrun-etl" \
      org.opencontainers.image.description="FoodRun daily city revenue job"
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 10001 etl
# bind-mount the wheels from the build stage instead of COPY: they never become a layer of the final image
RUN --mount=type=bind,from=build,source=/wheels,target=/wheels \
    pip install --no-cache-dir --no-index --find-links /wheels foodrun-etl
USER etl
WORKDIR /home/etl
ENTRYPOINT ["foodrun-etl"]
CMD ["--help"]
