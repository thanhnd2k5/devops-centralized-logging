FROM python:3.12-alpine

WORKDIR /app

COPY server.py /app/server.py

EXPOSE 8001

HEALTHCHECK --interval=5s --timeout=3s --start-period=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8001/health', timeout=2).read()"

CMD ["python", "-u", "/app/server.py"]
