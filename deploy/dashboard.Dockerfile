FROM node:22.18.0-bookworm-slim AS builder
WORKDIR /app/dashboard
COPY dashboard/package*.json ./
RUN npm ci --engine-strict
COPY dashboard/ ./
COPY docs/results /app/docs/results
RUN npm run build

FROM nginx:alpine
COPY deploy/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=builder /app/dashboard/dist /usr/share/nginx/html
EXPOSE 8080
