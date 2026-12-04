FROM python:3.12-slim
WORKDIR /sim
COPY server.py .
USER nobody
EXPOSE 502
CMD ["python", "-u", "server.py"]
