"""Las 16 capitales regionales como lentes precargadas, en orden de población (Censo 2024).

Cada una se arma con scripts/precargar_capitales.py, que corre los mismos pasos que las lentes de la demo
(precargar_lente.py, precargar_snifa.py con Firecrawl, el mapa base sin red y las capas del globo).

- `seia`: id de la comuna en el buscador del SEIA (sale de la lista que trae buscarProyecto.php).
- `cut`: código único territorial de la comuna (SUBDERE/INE).
- `sinca` y `dga`: la región como la escriben SINCA (M = Metropolitana) y las planillas de derechos de la DGA.
- `lat`/`lon`: el centro de la ciudad (plaza de armas, aproximado), donde abre el mapa.
"""
from __future__ import annotations

from typing import TypedDict


class Capital(TypedDict):
    comuna: str
    region: str
    seia: int
    cut: str
    sinca: str
    dga: str
    lat: float
    lon: float
    poblacion: int


# slug ▶ datos. El orden es el de la precarga: primero las más pobladas.
CAPITALES: dict[str, Capital] = {
    "santiago": {"comuna": "Santiago", "region": "Metropolitana", "seia": 1018, "cut": "13101", "sinca": "M",
                 "dga": "XIII", "lat": -33.4378, "lon": -70.6505, "poblacion": 438856},
    "antofagasta": {"comuna": "Antofagasta", "region": "Antofagasta", "seia": 1034, "cut": "02101", "sinca": "II",
                    "dga": "II", "lat": -23.6509, "lon": -70.3975, "poblacion": 401096},
    "temuco": {"comuna": "Temuco", "region": "La Araucanía", "seia": 1020, "cut": "09101", "sinca": "IX",
               "dga": "IX", "lat": -38.7359, "lon": -72.5904, "poblacion": 292518},
    "valparaiso": {"comuna": "Valparaíso", "region": "Valparaíso", "seia": 1145, "cut": "05101", "sinca": "V",
                   "dga": "V", "lat": -33.0458, "lon": -71.6197, "poblacion": 284938},
    "puerto-montt": {"comuna": "Puerto Montt", "region": "Los Lagos", "seia": 1027, "cut": "10101", "sinca": "X",
                     "dga": "X", "lat": -41.4693, "lon": -72.9424, "poblacion": 277040},
    "rancagua": {"comuna": "Rancagua", "region": "O'Higgins", "seia": 1036, "cut": "06101", "sinca": "VI",
                 "dga": "VI", "lat": -34.1708, "lon": -70.7444, "poblacion": 257744},
    "la-serena": {"comuna": "La Serena", "region": "Coquimbo", "seia": 1023, "cut": "04101", "sinca": "IV",
                  "dga": "IV", "lat": -29.9027, "lon": -71.2519, "poblacion": 250141},
    "arica": {"comuna": "Arica", "region": "Arica y Parinacota", "seia": 1002, "cut": "15101", "sinca": "XV",
              "dga": "XV", "lat": -18.4783, "lon": -70.3126, "poblacion": 241653},
    "talca": {"comuna": "Talca", "region": "Maule", "seia": 1037, "cut": "07101", "sinca": "VII",
              "dga": "VII", "lat": -35.4264, "lon": -71.6554, "poblacion": 232131},
    "concepcion": {"comuna": "Concepción", "region": "Biobío", "seia": 1022, "cut": "08101", "sinca": "VIII",
                   "dga": "VIII", "lat": -36.8270, "lon": -73.0503, "poblacion": 230375},
    "iquique": {"comuna": "Iquique", "region": "Tarapacá", "seia": 1007, "cut": "01101", "sinca": "I",
                "dga": "I", "lat": -20.2141, "lon": -70.1524, "poblacion": 199587},
    "chillan": {"comuna": "Chillán", "region": "Ñuble", "seia": 1246, "cut": "16101", "sinca": "XVI",
                "dga": "XVI", "lat": -36.6066, "lon": -72.1034, "poblacion": 190382},
    "valdivia": {"comuna": "Valdivia", "region": "Los Ríos", "seia": 1021, "cut": "14101", "sinca": "XIV",
                 "dga": "XIV", "lat": -39.8142, "lon": -73.2459, "poblacion": 170043},
    "copiapo": {"comuna": "Copiapó", "region": "Atacama", "seia": 1161, "cut": "03101", "sinca": "III",
                "dga": "III", "lat": -27.3668, "lon": -70.3323, "poblacion": 168831},
    "punta-arenas": {"comuna": "Punta Arenas", "region": "Magallanes", "seia": 1131, "cut": "12101", "sinca": "XII",
                     "dga": "XII", "lat": -53.1638, "lon": -70.9171, "poblacion": 132363},
    "coyhaique": {"comuna": "Coyhaique", "region": "Aysén", "seia": 1038, "cut": "11101", "sinca": "XI",
                  "dga": "XI", "lat": -45.5752, "lon": -72.0662, "poblacion": 57823},
}
