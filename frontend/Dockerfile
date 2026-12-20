FROM node:22-bookworm-slim
WORKDIR /web
ENV NEXT_TELEMETRY_DISABLED=1 INTERNAL_API=http://api:8010
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
RUN npm run build
CMD ["npm","start","--","--port","3010","--hostname","0.0.0.0"]
