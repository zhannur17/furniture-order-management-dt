FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY backend/requirements.txt /srv/backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt \
    && useradd --uid 10001 --create-home researcher \
    && mkdir -p /srv/results && chown researcher:researcher /srv/results
COPY backend/app/ /srv/backend/app/
COPY ml/models/ /srv/ml/models/
COPY ml/data/ATTRIBUTION.md /srv/ml/data/ATTRIBUTION.md
COPY data/reference/ /srv/data/reference/
COPY data/processed/ /srv/data/processed/
COPY data/manifest.csv /srv/data/manifest.csv
COPY data/data_dictionary.csv /srv/data/data_dictionary.csv
COPY emulator/ /srv/emulator/
COPY experiments/ /srv/experiments/
USER researcher
CMD ["python", "-m", "experiments.v4", "--mode", "sample", "--output", "results/v4-sample"]
