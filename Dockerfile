FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY server.py .

# OpenShift runs containers with arbitrary UIDs; explicitly set 1001 to satisfy
# the runAsNonRoot policy and avoid root-by-default behaviour.
USER 1001

EXPOSE 8053/udp
EXPOSE 8080/tcp

CMD ["python", "server.py"]
