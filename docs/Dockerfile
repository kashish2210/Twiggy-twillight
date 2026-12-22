FROM python:3.14.0-slim AS dependencies
WORKDIR /manual
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

FROM dependencies AS builder
COPY . .
COPY --from=twiggy *.py /twiggy/
COPY --from=twiggy static /twiggy/static
RUN --network=none python build_docs.py

FROM python:3.14.0-slim
WORKDIR /site
COPY --from=builder /manual/_build/html/ ./
USER 65534:65534
EXPOSE 8000
CMD ["python", "-B", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
