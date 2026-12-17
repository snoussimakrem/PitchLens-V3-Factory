FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements-dev.txt && useradd --create-home reviewer
COPY app.py engine.py extraction.py benchmark.py ./
COPY static static
COPY examples examples
USER reviewer
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8000"]
