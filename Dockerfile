FROM python:3.13.7-slim
WORKDIR /app
RUN pip install --no-cache-dir pipenv
COPY Pipfile Pipfile.lock ./
RUN pipenv install --system --deploy
COPY main.py ./
CMD ["python", "main.py"]