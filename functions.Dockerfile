# Worker-only image for Azure Functions Flex Consumption with OS dependencies.
# Flex Consumption supplies the Functions host; this image contains only the
# Python worker, MONAPOWER code, Python packages, and native runtime libraries.
FROM python:3.14-slim-bookworm AS build

ARG FUNCTIONS_PYTHON_WORKER_URL=https://aka.ms/azurefunctions/releases/python/3.14/worker/latest/azure-functions-python-worker-py314-linux-x64.tar.gz

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/* \
    && set -eux; \
       archive=azure-functions-python-worker-py314-linux-x64.tar.gz; \
       curl --fail --location "$FUNCTIONS_PYTHON_WORKER_URL" -o "/tmp/$archive"; \
       curl --fail --location "${FUNCTIONS_PYTHON_WORKER_URL}.sha256" -o /tmp/functions-worker-latest.sha256; \
       resolved_url="$(curl --silent --show-error --location --output /dev/null --write-out '%{url_effective}' "$FUNCTIONS_PYTHON_WORKER_URL")"; \
       curl --fail --location "${resolved_url}.sha256" -o /tmp/functions-worker-release.sha256; \
       cmp /tmp/functions-worker-latest.sha256 /tmp/functions-worker-release.sha256; \
       cd /tmp && sha256sum --check --strict functions-worker-release.sha256; \
       mkdir -p /opt/functions-worker; \
       tar -xzf "/tmp/$archive" -C /opt/functions-worker

WORKDIR /home/site/wwwroot
COPY function-requirements.txt /tmp/function-requirements.txt
RUN python -m pip install --no-cache-dir --only-binary=:all: \
    --target /home/site/wwwroot/.python_packages/lib/site-packages \
    -r /tmp/function-requirements.txt
COPY . /home/site/wwwroot

FROM python:3.14-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates libltdl7 libkrb5-3 libgssapi-krb5-2 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 --create-home --shell /usr/sbin/nologin app

WORKDIR /home/site/wwwroot
COPY --from=build /opt/functions-worker/ /opt/functions-worker/
COPY --from=build --chown=10001:10001 /home/site/wwwroot/ /home/site/wwwroot/
USER 10001:10001
ENTRYPOINT ["python", "/opt/functions-worker/worker.py"]
