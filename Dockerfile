FROM python:3.10-slim-bookworm AS build

RUN apt-get update && apt-get install -y --no-install-recommends \
    binutils patchelf zlib1g-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY . .

RUN pip install --no-cache-dir . pyinstaller staticx

RUN pyinstaller --onefile --name hive-server \
    --collect-all quart \
    --collect-all hypercorn \
    --copy-metadata quart \
    --copy-metadata hypercorn \
    run_server.py

RUN staticx dist/hive-server dist/hive-server-static

FROM scratch AS export
COPY --from=build /src/dist/hive-server-static /hive-server
