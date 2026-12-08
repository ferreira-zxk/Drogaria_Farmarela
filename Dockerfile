FROM python:3.15-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home app && mkdir -p /app/media && chown -R app:app /app/media && SECRET_KEY=build-only DATABASE_URL=postgresql://localhost/build python manage.py collectstatic --noinput
USER app
CMD ["sh","-c","exec gunicorn config.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 2 --error-logfile -"]

