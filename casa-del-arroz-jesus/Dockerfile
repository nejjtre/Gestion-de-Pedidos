FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TZ=America/Lima
RUN apt-get update && apt-get install -y --no-install-recommends tzdata default-mysql-client && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home tienda && chown -R tienda /app
USER tienda
EXPOSE 8000
CMD ["waitress-serve", "--listen=0.0.0.0:8000", "run:app"]
