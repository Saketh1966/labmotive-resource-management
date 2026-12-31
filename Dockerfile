FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY docs/ docs/
COPY source/ source/
COPY frontend/ frontend/
COPY scripts/ scripts/
COPY tests/ tests/

EXPOSE 8023
CMD ["uvicorn", "source.labmotive.api:app", "--host", "0.0.0.0", "--port", "8023"]
