FROM python:3.12-slim AS report
WORKDIR /report
COPY docker/model_report.py ml/models/metrics.json ml/models/equipment_metrics.json ml/models/unit_cycle_metrics.json ./
COPY ml/models/source_audit.json ./
RUN python model_report.py

FROM nginx:alpine
COPY frontend/default.conf /etc/nginx/conf.d/default.conf
COPY frontend/*.html frontend/*.css frontend/*.js /usr/share/nginx/html/
COPY frontend/catalog-photos.json /usr/share/nginx/html/
COPY frontend/vendor/ /usr/share/nginx/html/vendor/
COPY --from=report /report/index.html /usr/share/nginx/html/ml/index.html
