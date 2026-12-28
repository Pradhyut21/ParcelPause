FROM node:22-bookworm-slim AS dashboard
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1
COPY web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY web/ .
RUN npm run build

FROM python:3.13-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY parcel/ parcel/
COPY app.py .
COPY --from=dashboard /web/out web/out
RUN mkdir state && chown 10001:10001 state
USER 10001
EXPOSE 8787
CMD ["python","-m","uvicorn","app:create_app","--factory","--host","0.0.0.0","--port","8787"]
