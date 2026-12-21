FROM node:24.16.0-bookworm-slim AS cli
ENV NODE_OPTIONS=--dns-result-order=ipv4first
RUN npm install -g @openai/codex@0.163.0 --fetch-timeout=60000 --fetch-retries=2
FROM python:3.12.10-slim
COPY --from=cli /usr/local/bin/node /usr/local/bin/node
COPY --from=cli /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s /usr/local/lib/node_modules/@openai/codex/bin/codex.js /usr/local/bin/codex \
 && useradd -m -u 1001 app && mkdir -p /var/lib/khett-codex && chown app:app /var/lib/khett-codex
WORKDIR /app
COPY services/codex/requirements.lock.txt .
RUN pip install --no-cache-dir -r requirements.lock.txt
COPY services/codex/ .
USER 1001:1001
CMD ["uvicorn","app:app","--host","0.0.0.0","--port","8020","--no-access-log"]
