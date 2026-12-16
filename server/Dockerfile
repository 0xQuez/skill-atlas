# Skill Atlas service (JSON API + MCP streamable HTTP at /mcp).
# Build from the repo root: docker build -f server/Dockerfile -t skill-atlas .
#
# Works from a fresh clone: out/full/ is not in git, so the published Parquet files are downloaded
# from the Hugging Face dataset at build time.
# Works before and after the tiers/evidence changes: every server/*.py is copied, so modules that
# app.py imports later (tiers.py, evidence.py) come along. The optional evidence file is copied only
# when it exists; without it the server uses filter-only tiers.
FROM python:3.13-slim
WORKDIR /app
COPY server/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server/*.py ./
COPY eval/ /tmp/eval/
RUN mkdir -p /data \
 && if [ -f /tmp/eval/utility/run/evidence.json ]; then cp /tmp/eval/utility/run/evidence.json /app/evidence.json; fi \
 && rm -rf /tmp/eval \
 && python -c "import urllib.request as u; base='https://huggingface.co/datasets/0xQuez/skill-atlas/resolve/main/'; [u.urlretrieve(base + f, '/data/' + f) for f in ('verdicts_compact.parquet', 'search_api.parquet', 'headline.json')]"
ENV SKILL_ATLAS_DATA=/data/verdicts_compact.parquet SKILL_ATLAS_SEARCH=/data/search_api.parquet SKILL_ATLAS_STATS=/data/headline.json \
    DUCKDB_MEMORY=1GB DUCKDB_THREADS=2
EXPOSE 8765
# Container binds 0.0.0.0 inside the container only; publish it to localhost: docker run -p 127.0.0.1:8765:8765 skill-atlas
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8765"]
