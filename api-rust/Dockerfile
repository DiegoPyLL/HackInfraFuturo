# La API en Rust (api-rust/README.md). Se construye desde la raíz del repo, porque lleva parte de data/:
#
#   docker build -f api-rust/Dockerfile -t barrioscopio-rust .
#   docker run -p 8797:10000 -e PYTHON_ORIGEN=http://host.docker.internal:8798 barrioscopio-rust

# De data/lentes (~500 MB) solo lo que leen las rutas de Rust: las miniaturas de Cielo y, de cada comuna, el resumen,
# los proyectos, la salud, Carabineros y las plazas («Tu cuadra»)
FROM debian:bookworm-slim AS lentes
COPY data/lentes /lentes
RUN mkdir -p /out && cd /lentes && find . \( -path './*/cielo/*.png' -o -name resumen.json -o -name proyectos.geojson       -o -name salud.geojson -o -name comisarias.geojson -o -name areas_verdes.geojson \) -exec cp --parents {} /out/ \;

FROM rust:1-slim-bookworm AS construir
WORKDIR /src
# Primero solo las dependencias, para que Docker las reutilice mientras no cambie Cargo.lock
COPY api-rust/Cargo.toml api-rust/Cargo.lock ./
RUN mkdir src && echo "fn main() {}" > src/main.rs && cargo build --release --locked && rm -rf src
COPY api-rust/src ./src
RUN touch src/main.rs && cargo build --release --locked

# docker build --target pruebas: las pruebas de Rust (las corre el CI)
FROM construir AS pruebas
RUN cargo test --release --locked

FROM debian:bookworm-slim
RUN useradd --system --uid 10001 barrioscopio
COPY --from=construir /src/target/release/barrioscopio /usr/local/bin/barrioscopio
# Solo los datos de las rutas ya migradas (src/main.rs)
COPY data/salud /app/data/salud
COPY data/comunas/limites /app/data/comunas/limites
COPY data/comunas/indice.json data/comunas/icvu.json data/comunas/precios.json data/comunas/contornos.json      data/comunas/sae.csv data/comunas/sae.json /app/data/comunas/
COPY --from=lentes /out /app/data/lentes
# el registro de fuentes: qué servicio de GeoIDE tiene el plan regulador de cada región
COPY hif/zona/fuentes.csv /app/data/zona_fuentes.csv
WORKDIR /app
USER barrioscopio
# Modo público por defecto, como la imagen de Python: tope por IP y sin nombres de personas naturales
ENV ZONA_PUBLICO=1 DATOS_DIR=/app/data CACHE_DIR=/tmp/barrioscopio PORT=10000 PYTHON_ORIGEN=http://barrioscopio-python:10000 RUST_LOG=info
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=6s --start-period=5s CMD ["barrioscopio", "--sano"]
CMD ["barrioscopio"]
