# Runs the Selenium tests in headless Chromium. Used only by the pipeline and
# scripts/run-functional-tests.sh; never deployed or pushed.
FROM python:3.12-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium chromium-driver \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 HOME=/tmp \
    CHROME_BINARY=/usr/bin/chromium CHROMEDRIVER=/usr/bin/chromedriver
WORKDIR /tests
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY conftest.py test_taskflow.py ./

CMD ["pytest", "-p", "no:cacheprovider", "-v", "--junitxml=/reports/functional.xml"]
