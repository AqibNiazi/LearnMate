# Runtime image for untrusted learner code. Standard library only; no packages installed.
# Build:  docker build -t learnmate-python-runner:1 .\backend\docker\python-runner
ARG PYTHON_IMAGE=python:3.13.6-slim-bookworm
FROM ${PYTHON_IMAGE}

# Unprivileged user with no home directory and no login shell.
RUN groupadd --system --gid 10001 runner \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin runner \
 && python -m pip uninstall -y pip \
 && rm -f /usr/local/bin/pip /usr/local/bin/pip3 /usr/local/bin/pip3.*

# The only trusted code in the image. Root-owned and read-only.
RUN install -d -o root -g root -m 0555 /opt/runner
COPY --chown=root:root --chmod=0444 runner.py /opt/runner/runner.py

USER 10001:10001
WORKDIR /tmp
ENV PYTHONDONTWRITEBYTECODE=1

LABEL org.opencontainers.image.title="learnmate-python-runner" \
      org.opencontainers.image.description="Isolated Python runner for LearnMate"

# Fixed entrypoint: callers can only append runner arguments (size limits). Flags: -I isolated mode,
# -B no bytecode, -u unbuffered, -X utf8 UTF-8 I/O.
ENTRYPOINT ["python", "-I", "-B", "-u", "-X", "utf8", "/opt/runner/runner.py"]
