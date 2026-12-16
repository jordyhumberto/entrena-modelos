FROM python:3.12-slim
WORKDIR /srv
# Los modelos Transformers se usan en CPU para clasificar.
RUN pip install --no-cache-dir torch==2.6.* --index-url https://download.pytorch.org/whl/cpu
COPY requirements.txt requirements-transformers.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-transformers.txt
COPY app app
EXPOSE 8000
# La API. El consumidor usa la misma imagen con: python -m app.consumer
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
