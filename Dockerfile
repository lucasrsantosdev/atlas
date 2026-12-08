FROM python:3.13-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir '.[enterprise]'
CMD ["uvicorn","atlas.interfaces.enterprise_web:create_app","--factory","--host","0.0.0.0","--port","8000"]
