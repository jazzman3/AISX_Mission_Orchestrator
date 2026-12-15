FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 DB_PATH=/state/jobs.sqlite SOURCE_DIR=/app/sources
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && groupadd -g 10001 aisx && useradd -u 10001 -g aisx -M aisx && mkdir /state && chown aisx:aisx /state
COPY app app
COPY sources sources
COPY scripts/backup.py scripts/backup.py
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready',timeout=3)"
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000","--workers","1","--timeout-graceful-shutdown","60"]
