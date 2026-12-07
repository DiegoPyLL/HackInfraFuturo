"""Schemathesis: peticiones generadas desde la especificación OpenAPI contra las rutas /v1, válidas e inválidas.

Comprueba que ninguna responda 500, que los códigos, tipos de contenido y cuerpos calcen con lo documentado y que lo
inválido se rechace. Quedan fuera `preguntar` y `encargo` (gastan el modelo) y `satelite` (puede salir a la red).
"""

import pytest
import schemathesis
from hypothesis import HealthCheck, settings

from hif.zona import api, recursos

pytestmark = pytest.mark.skipif(not (recursos.LENTES_DIR / "nunoa" / "salud.geojson").is_file(),
                                reason="sin la precarga de Ñuñoa")

esquema = (schemathesis.openapi.from_asgi("/api/openapi.json", api.app)
           .include(path_regex=r"^/v1/")
           .exclude(path_regex=r"/(preguntar|encargo|satelite)$"))


@esquema.parametrize()
@settings(max_examples=30, deadline=None, suppress_health_check=list(HealthCheck))
def test_v1_cumple_su_especificacion(case):
    case.call_and_validate()
