"""El contrato de respuesta de `POST /api/preguntar` (#33), armado desde la investigación de zona.

Entrega `respuesta`, `citas`, `advertencias`, `fuentes`, `mapa`, `ficha` y `accion` (el formato del chat «Lo que viene»,
ya quitado) y suma las de «Lo que viene»: `lente`, `mapa.capas[]` (GeoJSON por tipo y estado,
con fuente y fecha), `tablero`, `escenarios`, `promesa_vs_historial`, `no_sabemos[]` con la solicitud sugerida,
`acciones[]` y `aclaracion`. Lo usan la API (`hif/zona/api.py`) y la herramienta `investigar_zona` del MCP.
"""

from __future__ import annotations

from typing import Any

from hif.zona import herramientas, investigar, lentes, plan

# Perfiles del contrato (vecino, municipio, profesional) ▶ perfiles del motor.
PERFIL_CHATBOT = {"vecino": "vivo_aqui", "municipio": "municipio", "profesional": "construyo"}
CERTEZA = {"oficial": "✔", "aproximado": "≈", "sin_dato": "?"}
TITULO_CAPA = {"norma": "Qué dice la norma", "construccion": "Qué se construye", "entorno": "Entorno",
               "alertas": "Alertas y riesgos", "conectividad": "Conectividad"}
# Capas que van al final de la ficha cuando traen datos, cualquiera sea el foco de la pregunta.
CAPAS_EXTRA = ("conectividad",)
ZOOM = {"punto": 16, "sector": 14, "comuna": 12}
MAX_MARCAR = 15


def _citas(puntos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    vistas, salida = set(), []
    for p in puntos:
        for c in p.get("citas") or []:
            clave = (c.get("fuente_id"), c.get("texto_citado"))
            if clave in vistas:
                continue
            vistas.add(clave)
            salida.append({"norma": c.get("titulo"), "articulo": c.get("articulo"), "texto": c.get("texto_citado"),
                           "url": c.get("url"), "oficial": bool(c.get("oficial")), "fecha": c.get("fecha")})
    return salida


def _texto(r: dict[str, Any]) -> str:
    if not r.get("disponible"):
        if p := r.get("prensa"):  # la frase de una noticia, copiada tal cual (hif/zona/noticias.py · desde_la_prensa)
            fecha = f", {p['fecha']}" if p.get("fecha") else ""
            return f"Según {p['medio']}{fecha} (prensa, no es dato oficial): «{p['frase']}» {p['url']}"
        return r.get("motivo") or ""
    titular = (r.get("respuesta") or "").strip()
    partes = [f"**{titular}**"] if titular else []
    puntos = [p for p in r.get("puntos") or [] if p["texto"].strip() != titular]  # el titular puede ser el 1.er punto
    if puntos:
        partes.append("\n".join(f"• {p['texto']}" for p in puntos))
    return "\n\n".join(partes)


def _ficha(ficha: dict[str, Any], foco: list[str]) -> dict[str, Any]:
    capas = []
    orden = list(foco or plan.FOCO_GENERAL)
    for capa in orden + [c for c in CAPAS_EXTRA if c not in orden]:
        items = [{"dato": d["etiqueta"], "valor": d["valor"], "fuente": d["fuente"], "url": d.get("url") or "",
                  "responsable": d.get("responsable") or "", "fecha": d.get("fecha") or "",
                  "certeza": CERTEZA.get(d.get("certeza"), "?"), "advertencia": d.get("advertencia") or ""}
                 for d in ficha.get("datos") or [] if d.get("capa") == capa]
        if items:
            capas.append({"titulo": TITULO_CAPA.get(capa, capa), "items": items})
    prensa = [{"dato": f"Prensa · {h.get('tema') or 'noticia'}", "valor": h["texto"],
               "fuente": ", ".join(r.get("medio") or r.get("titulo") or "" for r in h.get("referencias") or []),
               "url": (h.get("referencias") or [{}])[0].get("url", ""), "responsable": "Medios (no oficial)",
               "fecha": h.get("fecha") or "", "certeza": "≈", "advertencia": "Noticia, no dato oficial."}
              for h in ficha.get("hechos") or []]
    if prensa:
        capas.append({"titulo": "Lo que dice la prensa (no oficial)", "items": prensa})
    lugar = ficha.get("lugar") or {}
    return {"titulo": f"Tu zona · {lugar.get('nombre') or lugar.get('texto') or ''}", "capas": capas}


def _fuentes(ficha: dict[str, Any], proyectos: dict[str, Any]) -> list[dict[str, Any]]:
    vistas, salida = set(), []
    for d in ficha.get("datos") or []:
        if d.get("certeza") == "sin_dato" or (d.get("fuente"), d.get("url")) in vistas:
            continue
        vistas.add((d.get("fuente"), d.get("url")))
        salida.append({"titulo": d["fuente"], "url": d.get("url") or "", "oficial": d.get("certeza") == "oficial",
                       "vigencia": d.get("fecha") or ""})
    for c in (proyectos or {}).get("capas") or []:
        if (c["fuente"], c["url"]) not in vistas:
            vistas.add((c["fuente"], c["url"]))
            salida.append({"titulo": c["fuente"], "url": c["url"], "oficial": c.get("certeza") == "oficial",
                           "vigencia": c.get("fecha") or ""})
    for h in ficha.get("hechos") or []:
        for r in h.get("referencias") or []:
            if r.get("url") and ("web", r["url"]) not in vistas:
                vistas.add(("web", r["url"]))
                salida.append({"titulo": f"{r.get('medio') or ''} · {r.get('titulo') or ''}".strip(" ·"),
                               "url": r["url"], "oficial": False, "vigencia": h.get("fecha") or ""})
    return salida


def _mapa(lugar: dict[str, Any], ficha: dict[str, Any], proyectos: dict[str, Any], lente: dict[str, Any],
          cielo: dict[str, Any] | None = None) -> dict[str, Any]:
    puntos = [{"lat": p["lat"], "lon": p["lon"], "titulo": p.get("etiqueta") or d["etiqueta"],
               "tipo": p.get("tipo"), "certeza": CERTEZA.get(d.get("certeza"), "≈")}
              for d in ficha.get("datos") or [] for p in d.get("puntos") or [] if p.get("tipo") != "permiso"]
    capas = list((proyectos or {}).get("capas") or [])
    if capa := herramientas.capa_cielo(cielo):  # capa Cielo (#39): apagada, se enciende desde la interfaz
        capas.append(capa)
    marcar = [p for p in (proyectos or {}).get("proyectos") or []
              if p.get("estado") in ("en_tramite", "sancionado") and p.get("lat") is not None
              and p.get("tipo") in ("proyecto_seia", "unidad_sma", "solicitud", "concesion")][:MAX_MARCAR]
    puntos += [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
                "properties": {**{k: p.get(k) for k in ("id", "nombre", "titular", "estado", "fecha", "url",
                                                        "fuente", "tipo")}, "lat": p["lat"], "lon": p["lon"],
                               "certeza": p.get("certeza") or "✔"}} for p in marcar]
    return {"lat": lugar.get("lat"), "lon": lugar.get("lon"),
            "etiqueta": lugar.get("nombre") or lugar.get("texto"), "zoom": ZOOM.get(lugar.get("alcance"), 14),
            "radio_m": proyectos["radio_m"] if "radio_m" in (proyectos or {}) else lugar.get("radio_m"),
            "lente": lente.get("precarga") or None, "puntos": puntos,
            "capas": capas, "encender": [c["id"] for c in capas if c.get("visible")],
            "marcar": [p["id"] for p in marcar]}


def _capa_vecinos(rv: dict[str, Any]) -> dict[str, Any] | None:
    """Los reportes de vecinos (capa Calle, #38) como capa de la ficha: siempre marcados como no verificados."""
    if not rv.get("total"):
        return None
    g = rv.get("por_gravedad") or {}
    base = {"fuente": "Reportes de vecinos (Chile Claro, /calle)", "url": "", "responsable": "Vecinos (no verificado)",
            "fecha": (rv.get("ultimo") or "")[:10], "certeza": "≈", "advertencia": rv.get("aviso") or ""}
    gravedades = ", ".join(f"{n} {nombre}" for nombre, n in (("alta", g.get("alta")), ("media", g.get("media")),
                                                              ("baja", g.get("baja"))) if n)
    radio = rv.get("radio_m")
    items = [{**base, "dato": f"Reportes a menos de {radio} m" if radio else "Reportes cerca",
              "valor": f"{rv['total']} ({gravedades})" if gravedades else str(rv["total"])}]
    items += [{**base, "dato": tema, "valor": str(n)} for tema, n in (rv.get("por_tema") or {}).items()]
    return {"titulo": "Lo que cuentan los vecinos (no verificado)", "items": items}


def _no_sabemos(r: dict[str, Any], tablero: dict[str, Any], proyectos: dict[str, Any],
                ficha: dict[str, Any]) -> list[dict[str, str]]:
    salida = [{"dato": x, "solicitud": ""} for x in r.get("no_sabemos") or []]
    for c in (tablero or {}).get("tablero") or []:
        if c.get("solicitud"):
            s = c["solicitud"]
            salida.append({"dato": f"{c['nombre']}: {c['indicador']}",
                           "solicitud": f"{s['canal']} a {s['destinatario']}: «{s['borrador']}»"})
    salida += (proyectos or {}).get("no_sabemos") or []
    for d in ficha.get("datos") or []:
        if d.get("certeza") == "sin_dato":
            salida.append({"dato": d["valor"], "solicitud": d.get("advertencia") or ""})
    return salida


def construir(salida: dict[str, Any]) -> dict[str, Any]:
    """`salida` = `investigar.investigar_todo(...)`."""
    if "aclaracion" in salida and salida["aclaracion"].get("bloquea"):
        a = salida["aclaracion"]
        return {"respuesta": a["pregunta"], "aclaracion": a, "citas": [], "advertencias": [], "fuentes": [],
                "lente": None, "mapa": None, "ficha": None, "accion": None, "acciones": [], "tablero": [],
                "escenarios": [], "promesa_vs_historial": [], "reportes_vecinos": None, "cielo": None, "no_sabemos": [], "costo_usd": None}
    if "fuera_de_alcance" in salida:
        return {"respuesta": salida["fuera_de_alcance"]["mensaje"], "citas": [], "advertencias": [], "fuentes": [],
                "lente": None, "mapa": None, "ficha": None, "accion": None, "acciones": [], "tablero": [],
                "escenarios": [], "promesa_vs_historial": [], "reportes_vecinos": None, "cielo": None, "no_sabemos": [], "aclaracion": None, "costo_usd": None}
    if "error" in salida:
        return {"respuesta": salida["error"]["mensaje"], "citas": [], "advertencias": [], "fuentes": [],
                "lente": None, "mapa": None, "ficha": None, "accion": None, "acciones": [], "tablero": [],
                "escenarios": [], "promesa_vs_historial": [], "reportes_vecinos": None, "cielo": None, "no_sabemos": [], "aclaracion": None, "costo_usd": None}
    r = salida.get("respuesta") or {"disponible": False, "motivo": ""}
    ficha = salida.get("ficha") or {}
    proyectos = salida.get("proyectos") or {}
    tablero = salida.get("tablero") or {}
    lente = salida.get("lente") or {}
    acciones = (salida.get("acciones") or {}).get("items") or []
    paso = r.get("siguiente_paso") or {}
    accion = ({"titulo": paso.get("accion"), "destinatario": paso.get("destinatario"), "borrador": paso.get("borrador")}
              if paso.get("borrador") else
              {"titulo": acciones[0]["titulo"], "destinatario": acciones[0]["destinatario"],
               "borrador": acciones[0]["borrador"]} if acciones else None)
    advertencias = list(r.get("advertencias") or [])
    advertencias += [d["advertencia"] for d in ficha.get("datos") or []
                     if d.get("certeza") == "aproximado" and d["clave"].startswith("plan_comunal.")
                     and d.get("advertencia")][:1]
    vecinos = {k: v for k, v in (salida.get("reportes_vecinos") or {}).items() if k != "evento"}
    ficha_contrato = _ficha(ficha, ficha.get("foco") or [])
    if capa := _capa_vecinos(vecinos):
        ficha_contrato["capas"].append(capa)
    return {
        "respuesta": _texto(r) or "La ficha de tu zona está lista: cada dato trae su fuente.",
        "citas": _citas(r.get("puntos") or []),
        "advertencias": advertencias,
        "fuentes": _fuentes(ficha, proyectos),
        "lente": lente.get("lente"),
        "lente_info": {k: lente.get(k) for k in ("nombre", "icono", "motivo", "precarga", "precarga_comuna")},
        "mapa": _mapa(salida.get("lugar") or {}, ficha, proyectos, lente, salida.get("cielo")),
        "ficha": ficha_contrato,
        "tablero": tablero.get("tablero") or [],
        "escenarios": tablero.get("escenarios") or [],
        "proyectos": {"resumen": proyectos.get("resumen") or {}, "lista": proyectos.get("proyectos") or [],
                      "total": proyectos.get("total") or 0},
        "promesa_vs_historial": (salida.get("promesa") or {}).get("items") or [],
        "reportes_vecinos": vecinos or None,
        # Capa Cielo (#39): inferencia satelital, indicativa. Va aparte de la ficha y de las citas.
        "cielo": {k: v for k, v in (salida.get("cielo") or {}).items() if k != "evento"} or None,
        "no_sabemos": _no_sabemos(r, tablero, proyectos, ficha),
        "accion": accion,
        "acciones": acciones,
        "aclaracion": salida.get("aclaracion"),
        "clasificacion": {**{k: (salida.get("clasificacion") or {}).get(k) for k in
                             ("tipo", "tipo_nombre", "perfil", "perfil_nombre", "motivo")}, "lente": lente.get("lente")},
        "costo_usd": None,  # Mistral se cobra por token: el uso va aparte, sin inventar un precio
        "uso": (salida.get("fin") or {}).get("uso"),
    }


def preguntar(pregunta: str, perfil: str = "", lugar: str = "", lente: str = "") -> dict[str, Any]:
    """Lo que responde `POST /api/preguntar`: la investigación completa, en este contrato."""
    perfil = PERFIL_CHATBOT.get(perfil, perfil)
    return construir(investigar.investigar_todo(pregunta, lugar, perfil, lente=lente if lente in lentes.LENTES else ""))
