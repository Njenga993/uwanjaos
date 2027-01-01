# UwanjaOS: one image serves the React website and the Django API.
# Railway builds this straight from the repository.

# Stage 1: build the React site
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: the Django server, with the built site inside it
FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1
WORKDIR /app/backend

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=web /web/dist ./frontend_dist

# Gather the admin's styling (the secret key here is only for this build step)
RUN DEBUG=False SECRET_KEY=build-step-only python manage.py collectstatic --noinput

# Not as root
RUN useradd --create-home app && chown -R app /app
USER app

EXPOSE 8000
# Update the database, create the first administrator if ADMIN_EMAIL and
# ADMIN_PASSWORD are set (see DEPLOY.md), start the nightly-backup scheduler when
# RUN_SCHEDULER=True (hosts with no cron), then serve. $PORT overrides 8000.
CMD ["sh", "-c", "python manage.py migrate --noinput && { [ -z \"$ADMIN_EMAIL\" ] || python manage.py create_admin --email \"$ADMIN_EMAIL\" || true; } && { [ \"$RUN_SCHEDULER\" != True ] || python manage.py run_scheduler & } && exec gunicorn config.wsgi --bind 0.0.0.0:${PORT:-8000} --workers ${WEB_CONCURRENCY:-3} --access-logfile -"]
