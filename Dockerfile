FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app/ .

# Usuario sin privilegios
RUN useradd --create-home casino
USER casino

EXPOSE 8000

# Por defecto arranca la API. Para jugar en terminal: docker run -it <imagen> python main.py
CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
