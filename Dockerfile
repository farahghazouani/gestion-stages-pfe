FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ARG SERVICE
COPY services/${SERVICE}/ .
# le service ne tourne pas en root
RUN useradd --create-home appuser
USER appuser
