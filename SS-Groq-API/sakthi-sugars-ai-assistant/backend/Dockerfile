# ==============================================================================
# SAKTHI SUGARS AI ASSISTANT - BACKEND DOCKERFILE
# Python 3.11 Debian Bookworm with HTTPS Mirrors & Microsoft ODBC 18
# ==============================================================================

FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Use encrypted HTTPS apt mirrors (avoids ISP transparent HTTP proxy corruption & hash mismatches)
RUN sed -i 's|http://|https://|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
       curl \
       ca-certificates \
       gnupg \
       unixodbc \
       unixodbc-dev \
       odbcinst \
    && curl -sSL https://packages.microsoft.com/debian/12/prod/pool/main/m/msodbcsql18/msodbcsql18_18.4.1.1-1_amd64.deb -o /tmp/msodbcsql18.deb \
    && ACCEPT_EULA=Y dpkg -i /tmp/msodbcsql18.deb \
    && rm -f /tmp/msodbcsql18.deb \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies first (leverages Docker cache layer)
COPY requirements.txt /app/
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend application source code (excluding files defined in .dockerignore)
COPY . /app/

# Expose backend service port
EXPOSE 8007

# Run FastAPI backend with Uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8007"]
