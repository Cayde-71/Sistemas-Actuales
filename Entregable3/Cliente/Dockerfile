FROM python:3.12-slim
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends bash \
    && rm -rf /var/lib/apt/lists/*
COPY consulta.py ./
COPY .bashrc /root/.bashrc
CMD ["sleep", "infinity"]