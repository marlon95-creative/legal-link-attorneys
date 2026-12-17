FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
RUN useradd --system --create-home --uid 10001 lla && mkdir -p /var/lib/lla/storage && chown lla /var/lib/lla/storage
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
USER lla
EXPOSE 8000
ENTRYPOINT ["./entrypoint.sh"]
