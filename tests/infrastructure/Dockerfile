
FROM python:3.12-slim

WORKDIR /app

COPY requirements-infra-test.txt /app/requirements-infra-test.txt

RUN pip install --no-cache-dir -r requirements-infra-test.txt

CMD ["python", "-m", "pytest", "-v", "/app/tests/infrastructure"]
