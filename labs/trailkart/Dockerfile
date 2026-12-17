FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY trailkart ./trailkart
COPY loadgen.py .

RUN useradd --create-home --uid 10001 trailkart
USER trailkart

ENV PYTHONUNBUFFERED=1 \
    HOST=0.0.0.0

ENTRYPOINT ["python", "-m", "trailkart.serve"]
