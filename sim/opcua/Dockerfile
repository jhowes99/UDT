FROM python:3.12-slim
# asyncua is the OPC UA stack. Pinned so a rebuild serves the same protocol.
RUN pip install --no-cache-dir asyncua==2.2.0
WORKDIR /sim
COPY server.py .
USER nobody
EXPOSE 4840
CMD ["python", "-u", "server.py"]
