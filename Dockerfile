FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m aloqa && mkdir /data && chown aloqa /data
COPY server.py index.html ./
ENV HOST=0.0.0.0 DATABASE=/data/aloqa.db
USER aloqa
CMD ["python","server.py"]
