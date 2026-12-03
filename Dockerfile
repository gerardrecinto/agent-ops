FROM python:3.12-slim
RUN useradd -r -u 10001 agent
WORKDIR /app
COPY agentops agentops
COPY examples examples
USER 10001
ENV AGENTOPS_DB=/tmp/agentops.db PORT=8080
EXPOSE 8080
HEALTHCHECK CMD python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:8080/healthz')"
CMD ["python", "-m", "agentops.server"]
