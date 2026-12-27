
FROM python:3.12-slim

WORKDIR /srv

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

COPY app app
COPY frontend frontend

ENV DB_PATH=/data/ndr.db

EXPOSE 10000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import os,urllib.request; p=os.getenv('PORT','10000'); urllib.request.urlopen(f'http://127.0.0.1:{p}/health',timeout=3)"

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1"]
