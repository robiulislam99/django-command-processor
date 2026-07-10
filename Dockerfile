FROM python:3.12-slim

# System libraries GeoDjango needs (GEOS, GDAL, PROJ). Installed inside
# this image during the build step 
RUN apt-get update && apt-get install -y --no-install-recommends \
    binutils \
    libproj-dev \
    gdal-bin \
    libgdal-dev \
    libgeos-dev \
    libpq-dev \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
# The GDAL Python bindings must match the system libgdal version exactly,

RUN pip install --no-cache-dir GDAL==$(gdal-config --version)
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]