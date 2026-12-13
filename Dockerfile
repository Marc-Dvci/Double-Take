FROM python:3.13-slim
WORKDIR /report
COPY doubletake doubletake
COPY web web
COPY evidence/qnx.txt evidence/qnx.txt
RUN python -m doubletake demo
USER 65534:65534
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--directory", "out"]
