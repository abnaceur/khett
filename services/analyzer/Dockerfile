FROM python:3.12.10-slim
WORKDIR /app
COPY services/analyzer/requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY services/analyzer/ .
USER 1001:1001
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8010","--no-access-log"]
