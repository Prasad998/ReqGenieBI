# Dockerfile
# ----------
# NOT BUILT in this sandbox: no network to pull the base image or install
# packages. Written and reviewed, not executed -- treat like an unmerged
# PR that hasn't run in CI. Build/run it in your real environment:
#
#   docker build -t dwh-requirement-genie ./backend
#   docker run -p 8000:8000 --env-file backend/.env dwh-requirement-genie

FROM python:3.11-slim

WORKDIR /app

# System deps for python-docx/openpyxl/Pillow/reportlab (image + font libs)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libjpeg62-turbo-dev zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

COPY app/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY app /app/app
COPY locustfile.py /app/locustfile.py
COPY sample_data /app/sample_data

ENV PYTHONPATH=/app
EXPOSE 8000

# Liveness handled by /health; container orchestrators should point their
# readiness probe at /readiness (checks the knowledge_base is actually loadable).
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.requirement_genie_bi.main:app", "--host", "0.0.0.0", "--port", "8000"]
