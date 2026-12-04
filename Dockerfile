# Runs the TaskFoundry AI factory offline from the recorded model answers.
# Every gate (NOP, Oracle, mutants, upstream Click suite) runs for real inside the container.
#   docker build -t taskfoundry .
#   docker run --rm -v "$PWD/out:/app/out" taskfoundry
# Same Python patch release that recorded the run, so pytest output (and prompt hashes) match.
FROM python:3.12.2-slim
RUN apt-get update && apt-get install -y --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN git clone --depth 1 --branch 8.5.1 https://github.com/pallets/click.git .agent-run/baseline/click \
    && pip install --no-cache-dir flit_core==3.12.0 \
    && pip install --no-cache-dir --no-build-isolation --no-deps -e .agent-run/baseline/click
# Click's own suite reads the installed package metadata (tests/test_deprecations.py), as in the task images.
# Newer upstream Click, pinned, for the upstream-novelty gate.
RUN git clone --quiet --filter=blob:none --no-checkout https://github.com/pallets/click.git \
        .agent-run/cache/click-upstream-08b803cf32ce \
    && git -C .agent-run/cache/click-upstream-08b803cf32ce checkout --quiet 08b803cf32ceb2ae6a772c62d5da42757a897d44
COPY taskfoundry taskfoundry
COPY scripts scripts
COPY tests tests
COPY submission/ai-run submission/ai-run
ENTRYPOINT ["python", "-m", "taskfoundry"]
CMD ["replay", "--out", "out/replay"]
