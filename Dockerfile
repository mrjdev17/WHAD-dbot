# Use Python 3.11 explicitly to avoid distutils issues
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libcurl4-openssl-dev \
    libssl-dev \
    libnghttp2-dev \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Upgrade pip and install dependencies
RUN pip install --upgrade pip setuptools wheel
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Expose port (Railway will set PORT env var)
EXPOSE 8080

# Set environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Security: Admin credentials must be set via environment variables
# ADMIN_USERNAME (optional, defaults to 'admin')
# ADMIN_PASSWORD (REQUIRED, minimum 8 characters)
# Example: docker run -e ADMIN_PASSWORD="SecurePass123" ...

# Start command
CMD ["python", "app.py"] 