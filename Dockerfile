FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY radar /app/radar
COPY config.toml /app/config.toml
ENTRYPOINT ["python","-m","radar.cli"]
CMD ["run"]
