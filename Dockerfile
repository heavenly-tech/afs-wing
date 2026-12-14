# Reproducible environment for afs-wing (linux/arm64 and amd64).
#   docker build -t afs-wing:dev .
#   docker run --rm -v "$PWD":/app -w /app afs-wing:dev make all
FROM python:3.12-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MYSTRAN_TAG=19.0.0 \
    TYPST_VERSION=0.13.1

RUN apt-get update && apt-get install -y --no-install-recommends \
    make gcc g++ gfortran cmake git ca-certificates curl xz-utils \
    libfreetype6 libpng16-16 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt requirements.txt
COPY scripts/install-mystran.sh scripts/install-typst.sh scripts/ensure-mystran.sh \
    scripts/ci-compile-pdfs.sh /app/scripts/

RUN mkdir -p /opt/mystran && bash /app/scripts/install-mystran.sh /opt/mystran
ENV PATH="/opt/mystran/bin:${PATH}"

RUN pip install --no-cache-dir -r requirements.txt
RUN bash /app/scripts/install-typst.sh /usr/local

COPY . .
CMD ["make", "all"]