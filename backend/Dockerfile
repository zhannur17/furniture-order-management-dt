FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --uid 10001 --create-home appuser \
    && mkdir -p /srv/state \
    && chown appuser:appuser /srv/state
COPY backend/app/ app/
# Paths match app.ml_duration.ML_ROOT and app.reference_profile.DATA.
COPY ml/models/ /srv/ml/models/
COPY ml/data/ATTRIBUTION.md /srv/ml/data/ATTRIBUTION.md
COPY data/reference/ /srv/data/reference/
ENV SYLVA_FACTORY_RESOURCES_FILE=/srv/state/factory-resources.json
USER appuser
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
