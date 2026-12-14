FROM python:3.13-slim
WORKDIR /report
COPY doubletake doubletake
COPY web web
COPY evidence/qnx.txt evidence/qnx.txt
COPY evidence/matrix.txt evidence/matrix.txt
RUN python -m doubletake demo
USER 65534:65534
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=3s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/lab', timeout=2).read()"]
CMD ["python", "-m", "doubletake", "serve", "--container"]
