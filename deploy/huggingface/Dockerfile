# Hosted TaskFoundry workbench for a Hugging Face Docker Space.
# No model key is baked in: "Start the factory" replays the recorded Gemini answers and
# runs every gate (NOP, Oracle, Click's suite, mutants, scope charter) for real in this container.
# Harbor needs Docker, which a Space cannot run, so the page offers local pytest validation.
FROM python:3.12.2-slim
RUN apt-get update && apt-get install -y --no-install-recommends git less \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
RUN git clone --depth 1 --branch 8.5.1 https://github.com/pallets/click.git .agent-run/baseline/click \
    && pip install --no-cache-dir flit_core==3.12.0 \
    && pip install --no-cache-dir --no-build-isolation --no-deps -e .agent-run/baseline/click
RUN git clone --quiet --filter=blob:none --no-checkout https://github.com/pallets/click.git \
        .agent-run/cache/click-upstream-08b803cf32ce \
    && git -C .agent-run/cache/click-upstream-08b803cf32ce checkout --quiet 08b803cf32ceb2ae6a772c62d5da42757a897d44
COPY taskfoundry taskfoundry
COPY submission/ai-run submission/ai-run
COPY featured-run .agent-run/runs/a1f0c7000042
RUN chown -R user:user /app
USER user
ENV TASKFOUNDRY_PUBLIC=1 TASKFOUNDRY_FEATURED_RUN=a1f0c7000042 PYTHONUNBUFFERED=1
EXPOSE 7860
CMD ["python", "-m", "taskfoundry", "serve", "--port", "7860"]
