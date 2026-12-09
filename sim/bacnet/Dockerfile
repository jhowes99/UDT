FROM python:3.12-slim
# bacpypes3 is the BACnet/IP stack. Pinned so a rebuild serves the same protocol.
RUN pip install --no-cache-dir bacpypes3==0.1.1
WORKDIR /sim
COPY server.py .
USER nobody
EXPOSE 47808/udp
CMD ["python", "-u", "server.py"]
