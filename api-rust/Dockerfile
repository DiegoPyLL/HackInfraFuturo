# La API en Rust (api-rust/README.md). Se construye desde la raíz del repo, porque lleva parte de data/:
#
#   docker build -f api-rust/Dockerfile -t barrioscopio-rust .
#   docker run -p 8797:10000 -e PYTHON_ORIGEN=http://host.docker.internal:8798 barrioscopio-rust
FROM rust:1-slim-bookworm AS construir
WORKDIR /src
# Primero solo las dependencias, para que Docker las reutilice mientras no cambie Cargo.lock
COPY api-rust/Cargo.toml api-rust/Cargo.lock ./
RUN mkdir src && echo "fn main() {}" > src/main.rs && cargo build --release --locked && rm -rf src
COPY api-rust/src ./src
RUN touch src/main.rs && cargo build --release --locked

FROM debian:bookworm-slim
RUN useradd --system --uid 10001 barrioscopio
COPY --from=construir /src/target/release/barrioscopio /usr/local/bin/barrioscopio
# Solo los datos de las rutas ya migradas (src/main.rs): salud de los datos y límites de las comunas
COPY data/salud /app/data/salud
COPY data/comunas/limites /app/data/comunas/limites
WORKDIR /app
USER barrioscopio
ENV DATOS_DIR=/app/data PORT=10000 PYTHON_ORIGEN=http://barrioscopio-python:10000 RUST_LOG=info
EXPOSE 10000
HEALTHCHECK --interval=30s --timeout=6s --start-period=5s CMD ["barrioscopio", "--sano"]
CMD ["barrioscopio"]
