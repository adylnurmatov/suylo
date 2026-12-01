# Stage 1: build the SPA
FROM node:20-alpine AS build
WORKDIR /web
COPY package.json package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci; else npm install --no-audit --no-fund; fi
COPY . .
RUN npm run build

# Stage 2: Nginx serves the SPA and proxies /api to the backend
FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY --from=build /web/dist /usr/share/nginx/html
ENV SERVER_NAME=localhost
EXPOSE 80 443
