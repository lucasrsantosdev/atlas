FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-por tesseract-ocr-eng && rm -rf /var/lib/apt/lists/*
COPY . .
RUN pip install --no-cache-dir '.[enterprise,vector,reranker]'
CMD ["uvicorn","atlas.interfaces.multidomain_web:create_app","--factory","--host","0.0.0.0","--port","8000"]
