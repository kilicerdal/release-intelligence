FROM node:24.21.0-bookworm AS node
FROM python:3.13.18-bookworm
COPY --from=node /usr/local/bin/node /usr/local/bin/node
COPY --from=node /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/npm
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm
ENV NEXT_TELEMETRY_DISABLED=1 PYTHONDONTWRITEBYTECODE=1 WEB_HOST=0.0.0.0 PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
WORKDIR /opt/release
COPY package.json package-lock.json requirements.txt ./
RUN npm ci && node_modules/.bin/playwright install --with-deps chromium --only-shell && python -m venv .venv && .venv/bin/pip install --no-cache-dir -r requirements.txt
COPY . .
RUN npm run build && useradd --create-home reviewer && chown -R reviewer:reviewer /opt/release
USER reviewer
CMD ["sh","scripts/start.sh","--seed"]
