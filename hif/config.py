"""Almacén central de llaves API.

Es el único módulo que lee credenciales. Las toma del archivo `.env` en la raíz
del repo (lo crea `scripts/set_keys.py`), de `.env.local` (llaves personales que
no se comparten; gana sobre `.env`) o de variables ya exportadas en la shell, que
tienen prioridad sobre ambos. `SPECS` declara qué variables usa cada servicio.
De ahí salen el chequeo, el script de llaves y `.env.example`.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
ENV_LOCAL = ROOT / ".env.local"

# Primero .env.local: con override=False, lo que ya quedó cargado no lo pisa .env (ni lo exportado en la shell).
load_dotenv(ENV_LOCAL, override=False)
load_dotenv(ENV_FILE, override=False)


class MissingKey(RuntimeError):
    """Faltan una o más variables obligatorias de un servicio."""

    def __init__(self, service: str, names: list[str]):
        super().__init__(f"{service}: faltan {', '.join(names)} (corre scripts/set_keys.py)")
        self.service = service
        self.names = names


@dataclass(frozen=True)
class Var:
    name: str
    help: str
    secret: bool = True
    required: bool = True
    default: str = ""


@dataclass(frozen=True)
class ServiceSpec:
    label: str
    required: bool  # si es False, el chequeo no falla cuando no está configurado
    signup: str  # dónde se obtiene la llave
    vars: tuple[Var, ...]


SPECS: dict[str, ServiceSpec] = {
    "claude": ServiceSpec(
        label="Anthropic (Claude)",
        required=True,
        signup="https://platform.claude.com/settings/keys",
        vars=(
            Var(
                "ANTHROPIC_API_KEY",
                "Llave de la Claude API. Opcional si ya hiciste `ant auth login`.",
                required=False,
            ),
        ),
    ),
    "mistral": ServiceSpec(
        label="Mistral AI",
        required=False,
        signup="https://console.mistral.ai/api-keys",
        vars=(
            Var("MISTRAL_API_KEY", "Llave de la API de Mistral (Authorization: Bearer)"),
            Var("GOOGLE_API_KEY", "Llave de Gemini (Google AI Studio): redacta si Mistral no responde (opcional)",
                required=False),
            Var(
                "MISTRAL_MODEL",
                "Modelo por defecto (mistral-small-latest, mistral-medium-latest, mistral-large-latest…)",
                secret=False,
                required=False,
                default="mistral-small-latest",
            ),
        ),
    ),
    "cerebras": ServiceSpec(
        label="Cerebras",
        required=False,
        signup="https://cloud.cerebras.ai → API keys (pide un medio de pago; da US$ 5 de crédito por 30 días)",
        vars=(
            Var("CEREBRAS_API_KEY", "Llave de Cerebras Inference (Authorization: Bearer)"),
            Var(
                "CEREBRAS_MODEL",
                "Modelo por defecto (gpt-oss-120b, qwen-3.8-27b)",
                secret=False,
                required=False,
                default="gpt-oss-120b",
            ),
        ),
    ),
    "payku": ServiceSpec(
        label="Payku",
        required=True,
        signup="https://des.payku.cl (sandbox) · https://app.payku.cl (producción) → Integración → Tokens",
        vars=(
            Var("PAYKU_ENV", "sandbox o production", secret=False, default="sandbox"),
            Var("PAYKU_PUBLIC_TOKEN", "Token público (va en Authorization: Bearer)"),
            Var(
                "PAYKU_PRIVATE_TOKEN",
                "Token privado (solo firma HMAC; suscripciones, anulaciones, mall)",
                required=False,
            ),
        ),
    ),
    "croma": ServiceSpec(
        label="Croma",
        required=True,
        signup="https://platform.usecroma.com → API keys (llave de organización)",
        vars=(Var("CROMA_API_KEY", "Llave de organización croma_live_…"),),
    ),
    "supabase": ServiceSpec(
        label="Supabase (copia de la bitácora y de los pedidos)",
        required=False,
        signup="https://supabase.com/dashboard → proyecto → Settings ▶ API Keys",
        vars=(Var("SUPABASE_URL", "https://<proyecto>.supabase.co (Settings ▶ API ▶ Project URL)", secret=False),
              Var("SUPABASE_SECRET_KEY", "Llave secreta sb_secret_… (nunca en el navegador)")),
    ),
    "firecrawl": ServiceSpec(
        label="Firecrawl",
        required=True,
        signup="https://www.firecrawl.dev/app/api-keys",
        vars=(Var("FIRECRAWL_API_KEY", "Llave fc-…"),
              Var("FIRECRAWL_API_KEY_RESPALDO", "Otra llave fc-…, para cuando la principal se queda sin créditos",
                  required=False)),
    ),
    "elevenlabs": ServiceSpec(
        label="ElevenLabs",
        required=True,
        signup="https://elevenlabs.io/app/settings/api-keys",
        vars=(
            Var("ELEVENLABS_API_KEY", "Llave (header xi-api-key)"),
            Var(
                "ELEVENLABS_AGENT_ID",
                "Agente de voz del globo (lo crea scripts/crear_agente_voz.py; vacío: el globo busca sin agente)",
                secret=False,
                required=False,
            ),
            Var(
                "ELEVENLABS_VOICE_ID",
                "Voz para La Ley Clara (vacía: la primera voz en español de la cuenta)",
                secret=False,
                required=False,
            ),
        ),
    ),
    "google_maps": ServiceSpec(
        label="Google Maps Platform",
        required=False,
        signup="https://console.cloud.google.com/google/maps-apis/credentials (activa Geocoding, Street View Static y Map Tiles)",
        vars=(
            Var("GOOGLE_MAPS_API_KEY",
                "Llave de SERVIDOR: restríngela a Geocoding API y Street View Static API. No va al navegador"),
            Var("GOOGLE_MAPS_BROWSER_KEY",
                "Llave de NAVEGADOR para el globo 3D: restríngela a Map Tiles API y a tu dominio "
                "(http://localhost:5173/*). Vacía: el globo usa Cesium ion u OpenStreetMap",
                required=False),
            Var("GOOGLE_MAPS_MAP_ID", "Map ID para marcadores avanzados (vacío: DEMO_MAP_ID)",
                secret=False, required=False, default="DEMO_MAP_ID"),
        ),
    ),
    "cesium": ServiceSpec(
        label="Cesium ion (globo 3D del dashboard)",
        required=False,
        signup="https://ion.cesium.com/tokens (cuenta gratis; restringe el token a http://localhost:5173)",
        vars=(Var("CESIUM_ION_TOKEN",
                  "Token de NAVEGADOR: terreno mundial, edificios OSM 3D e imagen satelital en el globo. "
                  "Vacío: el globo usa la imagen de OpenStreetMap, plana"),),
    ),
    "wallbit": ServiceSpec(
        label="Wallbit (solo lectura)",
        required=False,
        signup="App de Wallbit → Settings → API Keys (scope read)",
        vars=(Var("WALLBIT_API_KEY", "Llave X-API-Key; crea una con scope read solamente"),),
    ),
    "buk": ServiceSpec(
        label="Buk",
        required=False,
        signup="Buk → Configuración → Accesos API → Crear nueva API Key",
        vars=(
            Var("BUK_TENANT", "Subdominio de la empresa: <tenant>.buk.cl", secret=False),
            Var("BUK_AUTH_TOKEN", "Token (header auth_token)"),
        ),
    ),
}


def mask(value: str) -> str:
    """Muestra solo el inicio y el final de un secreto."""
    if not value:
        return "—"
    if len(value) <= 10:
        return "…"
    return f"{value[:4]}…{value[-3:]}"


def value(name: str) -> str:
    """Valor actual de una variable, con su default si está vacía."""
    for spec in SPECS.values():
        for var in spec.vars:
            if var.name == name:
                return os.environ.get(name, "").strip() or var.default
    raise KeyError(f"{name} no está declarada en config.SPECS")


def missing(service: str) -> list[str]:
    """Variables obligatorias de `service` que están vacías. No toca la red."""
    return [v.name for v in SPECS[service].vars if v.required and not value(v.name)]


def status() -> dict[str, str]:
    """`{servicio: "configured" | "missing"}` para todos los servicios."""
    return {name: "missing" if missing(name) else "configured" for name in SPECS}


@dataclass(frozen=True)
class Credentials(Mapping[str, str]):
    service: str
    values: Mapping[str, str]

    def __getitem__(self, name: str) -> str:
        return self.values[name]

    def __iter__(self):
        return iter(self.values)

    def __len__(self) -> int:
        return len(self.values)

    def __repr__(self) -> str:
        secret = {v.name for v in SPECS[self.service].vars if v.secret}
        shown = {k: mask(v) if k in secret else v for k, v in self.values.items()}
        return f"Credentials({self.service!r}, {shown})"


def get(service: str) -> Credentials:
    """Credenciales de `service`; lanza `MissingKey` si falta alguna obligatoria."""
    if absent := missing(service):
        raise MissingKey(service, absent)
    return Credentials(service, {v.name: value(v.name) for v in SPECS[service].vars})
