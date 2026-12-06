"""Las 16 capitales regionales y las comunas del Gran Santiago como lentes precargadas, por población (Censo 2024).

Cada una se arma con scripts/precargar_capitales.py, que corre los mismos pasos que las lentes de la demo
(precargar_lente.py, precargar_snifa.py con Firecrawl, el mapa base sin red y las capas del globo).

- `seia`: id de la comuna en el buscador del SEIA (sale de la lista que trae buscarProyecto.php).
- `cut`: código único territorial de la comuna (SUBDERE/INE).
- `sinca` y `dga`: la región como la escriben SINCA (M = Metropolitana) y las planillas de derechos de la DGA.
- `lat`/`lon`: el centro de la ciudad (plaza de armas, aproximado), donde abre el mapa.
"""
from __future__ import annotations

import json
from pathlib import Path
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

# Las comunas del Gran Santiago (Provincia de Santiago, Puente Alto y San Bernardo) sin Santiago ni Estación Central,
# que ya están. Población del Censo 2024 (data/comunas/indice.json), centro = punto interior del límite comunal oficial
# (data/comunas/limites/13.geojson). Su mapa base sin red es el de Santiago (cubre 40 km a la redonda).
GRAN_SANTIAGO: dict[str, Capital] = {
    "puente-alto": {"comuna": "Puente Alto", "region": "Metropolitana", "seia": 1012, "cut": "13201", "sinca": "M", "dga": "XIII", "lat": -33.5966, "lon": -70.5512, "poblacion": 568086},
    "maipu": {"comuna": "Maipú", "region": "Metropolitana", "seia": 1009, "cut": "13119", "sinca": "M", "dga": "XIII", "lat": -33.5209, "lon": -70.809, "poblacion": 503635},
    "la-florida": {"comuna": "La Florida", "region": "Metropolitana", "seia": 1363, "cut": "13110", "sinca": "M", "dga": "XIII", "lat": -33.5336, "lon": -70.5452, "poblacion": 374836},
    "san-bernardo": {"comuna": "San Bernardo", "region": "Metropolitana", "seia": 1017, "cut": "13401", "sinca": "M", "dga": "XIII", "lat": -33.6356, "lon": -70.687, "poblacion": 306371},
    "las-condes": {"comuna": "Las Condes", "region": "Metropolitana", "seia": 1008, "cut": "13114", "sinca": "M", "dga": "XIII", "lat": -33.4261, "lon": -70.5151, "poblacion": 296134},
    "nunoa": {"comuna": "Ñuñoa", "region": "Metropolitana", "seia": 1011, "cut": "13120", "sinca": "M", "dga": "XIII", "lat": -33.4614, "lon": -70.6009, "poblacion": 241467},
    "penalolen": {"comuna": "Peñalolén", "region": "Metropolitana", "seia": 1368, "cut": "13122", "sinca": "M", "dga": "XIII", "lat": -33.4846, "lon": -70.5121, "poblacion": 236478},
    "pudahuel": {"comuna": "Pudahuel", "region": "Metropolitana", "seia": 1077, "cut": "13124", "sinca": "M", "dga": "XIII", "lat": -33.419, "lon": -70.8638, "poblacion": 227820},
    "quilicura": {"comuna": "Quilicura", "region": "Metropolitana", "seia": 1103, "cut": "13125", "sinca": "M", "dga": "XIII", "lat": -33.3592, "lon": -70.7416, "poblacion": 205624},
    "la-pintana": {"comuna": "La Pintana", "region": "Metropolitana", "seia": 1365, "cut": "13112", "sinca": "M", "dga": "XIII", "lat": -33.5809, "lon": -70.6357, "poblacion": 175421},
    "el-bosque": {"comuna": "El Bosque", "region": "Metropolitana", "seia": 1360, "cut": "13105", "sinca": "M", "dga": "XIII", "lat": -33.5645, "lon": -70.678, "poblacion": 155257},
    "recoleta": {"comuna": "Recoleta", "region": "Metropolitana", "seia": 1370, "cut": "13127", "sinca": "M", "dga": "XIII", "lat": -33.4059, "lon": -70.6334, "poblacion": 154615},
    "san-miguel": {"comuna": "San Miguel", "region": "Metropolitana", "seia": 1371, "cut": "13130", "sinca": "M", "dga": "XIII", "lat": -33.4937, "lon": -70.6512, "poblacion": 150829},
    "providencia": {"comuna": "Providencia", "region": "Metropolitana", "seia": 1026, "cut": "13123", "sinca": "M", "dga": "XIII", "lat": -33.4266, "lon": -70.6128, "poblacion": 143974},
    "renca": {"comuna": "Renca", "region": "Metropolitana", "seia": 1081, "cut": "13128", "sinca": "M", "dga": "XIII", "lat": -33.3989, "lon": -70.7295, "poblacion": 143622},
    "quinta-normal": {"comuna": "Quinta Normal", "region": "Metropolitana", "seia": 1119, "cut": "13126", "sinca": "M", "dga": "XIII", "lat": -33.428, "lon": -70.6998, "poblacion": 129351},
    "cerro-navia": {"comuna": "Cerro Navia", "region": "Metropolitana", "seia": 1114, "cut": "13103", "sinca": "M", "dga": "XIII", "lat": -33.4245, "lon": -70.7457, "poblacion": 127250},
    "macul": {"comuna": "Macul", "region": "Metropolitana", "seia": 1025, "cut": "13118", "sinca": "M", "dga": "XIII", "lat": -33.4987, "lon": -70.6009, "poblacion": 123800},
    "conchali": {"comuna": "Conchalí", "region": "Metropolitana", "seia": 1115, "cut": "13104", "sinca": "M", "dga": "XIII", "lat": -33.3876, "lon": -70.6736, "poblacion": 121587},
    "independencia": {"comuna": "Independencia", "region": "Metropolitana", "seia": 1117, "cut": "13108", "sinca": "M", "dga": "XIII", "lat": -33.412, "lon": -70.6665, "poblacion": 116943},
    "lo-barnechea": {"comuna": "Lo Barnechea", "region": "Metropolitana", "seia": 1094, "cut": "13115", "sinca": "M", "dga": "XIII", "lat": -33.2952, "lon": -70.3916, "poblacion": 112620},
    "la-granja": {"comuna": "La Granja", "region": "Metropolitana", "seia": 1364, "cut": "13111", "sinca": "M", "dga": "XIII", "lat": -33.5373, "lon": -70.6222, "poblacion": 112022},
    "la-cisterna": {"comuna": "La Cisterna", "region": "Metropolitana", "seia": 1362, "cut": "13109", "sinca": "M", "dga": "XIII", "lat": -33.5283, "lon": -70.6636, "poblacion": 103157},
    "huechuraba": {"comuna": "Huechuraba", "region": "Metropolitana", "seia": 1116, "cut": "13107", "sinca": "M", "dga": "XIII", "lat": -33.3657, "lon": -70.6431, "poblacion": 101808},
    "pedro-aguirre-cerda": {"comuna": "Pedro Aguirre Cerda", "region": "Metropolitana", "seia": 1369, "cut": "13121", "sinca": "M", "dga": "XIII", "lat": -33.4907, "lon": -70.676, "poblacion": 96062},
    "san-joaquin": {"comuna": "San Joaquín", "region": "Metropolitana", "seia": 1028, "cut": "13129", "sinca": "M", "dga": "XIII", "lat": -33.4948, "lon": -70.6284, "poblacion": 95602},
    "lo-prado": {"comuna": "Lo Prado", "region": "Metropolitana", "seia": 1367, "cut": "13117", "sinca": "M", "dga": "XIII", "lat": -33.446, "lon": -70.7232, "poblacion": 91290},
    "la-reina": {"comuna": "La Reina", "region": "Metropolitana", "seia": 1366, "cut": "13113", "sinca": "M", "dga": "XIII", "lat": -33.4483, "lon": -70.5339, "poblacion": 89870},
    "lo-espejo": {"comuna": "Lo Espejo", "region": "Metropolitana", "seia": 1118, "cut": "13116", "sinca": "M", "dga": "XIII", "lat": -33.5178, "lon": -70.6885, "poblacion": 87295},
    "vitacura": {"comuna": "Vitacura", "region": "Metropolitana", "seia": 1030, "cut": "13132", "sinca": "M", "dga": "XIII", "lat": -33.3803, "lon": -70.5664, "poblacion": 86420},
    "cerrillos": {"comuna": "Cerrillos", "region": "Metropolitana", "seia": 1113, "cut": "13102", "sinca": "M", "dga": "XIII", "lat": -33.5015, "lon": -70.715, "poblacion": 85041},
    "san-ramon": {"comuna": "San Ramón", "region": "Metropolitana", "seia": 1372, "cut": "13131", "sinca": "M", "dga": "XIII", "lat": -33.537, "lon": -70.6418, "poblacion": 76002},
}

# El resto de las comunas del país, por población: lo arma scripts/generar_resto.py.
RESTO: dict[str, Capital] = json.loads((Path(__file__).with_name("comunas_resto.json")).read_text(encoding="utf-8"))

GRUPOS = {"capitales": CAPITALES, "gran-santiago": GRAN_SANTIAGO, "resto": RESTO}
# Todas juntas, para buscar cualquiera por slug (los scripts de capas y el mapa base sin red).
PRECARGAS: dict[str, Capital] = {**RESTO, **GRAN_SANTIAGO, **CAPITALES}
