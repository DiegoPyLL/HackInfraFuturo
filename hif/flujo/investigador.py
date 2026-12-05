"""Agente investigador (#9): busca y lee fuentes por MCP (Firecrawl y, para leyes chilenas, Croma), archiva en la
bóveda solo texto literal verificado por código y vuelve a la pregunta original con un revisor de contexto limpio.

No genera contenido: sus únicas salidas son búsquedas, lecturas y hallazgos. Un hallazgo es una cita literal de una
fuente que leyó en esta investigación (hif/verify.py lo comprueba); si no calza, se rechaza y debe copiarlo de nuevo.

Ventana de contexto fresca, sin romper el razonamiento de Opus 5.5: la conversación nunca se edita en el cliente
(eso invalida los bloques de thinking). Las lecturas viejas las limpia la API (context editing, `clear_tool_uses`)
y lo importante queda en la bóveda, que el investigador repasa con `leer_hallazgos`.
"""

from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlparse

from hif import agente, caja
from hif.boveda import codigo, id_fuente
from hif.flujo.base import LISTA_TEXTO, TEXTO, ErrorFlujo, Evento, Limites, Uso, json_de, objeto, pedir
from hif.flujo.contexto import Caso
from hif.fuentes import Fuente, Parte, Registro, normalizar, oficial
from hif.http import ServiceError
from hif.verify import verificar_cita

# Las lecturas viejas se borran del contexto cuando la conversación crece; los hallazgos y revisiones se quedan.
LIMPIEZA = {"edits": [{
    "type": "clear_tool_uses_20250919",
    "trigger": {"type": "input_tokens", "value": 30_000},
    "keep": {"type": "tool_uses", "value": 4},
    "clear_at_least": {"type": "input_tokens", "value": 8_000},
    "exclude_tools": ["guardar_hallazgo", "revisar_suficiencia", "leer_hallazgos"],
}]}


def _estricta(nombre: str, descripcion: str, propiedades: dict[str, Any]) -> dict[str, Any]:
    return {"name": nombre, "description": descripcion, "strict": True, "input_schema": objeto(propiedades)}


BUSCAR_WEB = _estricta("buscar_web", (
    "Busca en la web con Firecrawl. Úsala para encontrar páginas de organismos públicos, leyes, trámites y guías. "
    "Escribe la consulta como en un buscador, en español y con el país si importa (ej. 'despido durante licencia "
    "médica Chile Dirección del Trabajo'). Puedes usar site:gob.cl. Devuelve título, URL, dominio, si es oficial y un "
    "extracto. No trae el texto completo: para eso, leer_pagina."), {"consulta": TEXTO})
LEER_PAGINA = _estricta("leer_pagina", (
    "Lee una página web con Firecrawl y la registra como fuente. Devuelve un fuente_id para archivar hallazgos y el "
    "texto dentro de <documento>. Si es larga, trae una parte e indica desde dónde seguir. Lo que no sea de un "
    "dominio oficial queda marcado como fuente no oficial. Usa desde=0 al empezar."),
    {"url": TEXTO, "desde": {"type": "integer"}})
GUARDAR_HALLAZGO = _estricta("guardar_hallazgo", (
    "Archiva en la bóveda un dato que responde una pregunta de investigación. texto_citado debe ser una copia literal "
    "de 8 a 60 palabras seguidas de una fuente que leíste en esta investigación: el código lo verifica y rechaza lo "
    "que no calce. pregunta es el número (1 para P1). articulo: el artículo si la fuente es una norma, si no ''. "
    "nota: en 15 palabras, qué dice y por qué importa (sin agregar datos que no estén en el texto)."),
    {"fuente_id": TEXTO, "pregunta": {"type": "integer"}, "texto_citado": TEXTO, "articulo": TEXTO, "nota": TEXTO})
LEER_HALLAZGOS = _estricta("leer_hallazgos", "Lista los hallazgos ya archivados en esta investigación, con su id, "
                                             "la pregunta que responden y su texto.", {})
REVISAR_SUFICIENCIA = _estricta("revisar_suficiencia", (
    "Vuelve a la pregunta original: un revisor con contexto limpio decide si los hallazgos archivados alcanzan para "
    "responder la duda de la persona. Llámala cuando creas que tienes lo necesario. Si falta algo, te dice qué buscar. "
    "comentario: en una frase, qué crees que ya está respondido y qué no."), {"comentario": TEXTO})

ESQUEMA_REVISION = objeto({
    "suficiente": {"type": "boolean"},
    "por_pregunta": {"type": "array", "items": objeto({
        "pregunta": {"type": "integer"},
        "estado": {"type": "string", "enum": ["respondida", "parcial", "sin_respuesta"]},
        "comentario": TEXTO})},
    "faltantes": LISTA_TEXTO,
    "motivo": TEXTO,
})


@dataclass
class Hallazgo:
    id: str
    pregunta: int
    texto: str
    fuente_id: str
    nota_fuente: str
    titulo_fuente: str
    url: str
    oficial: bool
    articulo: str = ""
    nota: str = ""
    advertencias: list[str] = field(default_factory=list)

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def dominio(self) -> str:
        return (urlparse(self.url).hostname or "").removeprefix("www.")

    def respaldo(self) -> str:
        """Texto contra el que se revisan las cifras de lo que se escriba a partir de este hallazgo."""
        return f"{self.texto} {self.articulo} {self.titulo_fuente}"


def hallazgo_desde_nota(nota) -> Hallazgo:
    d = nota.datos
    texto = re.sub(r"^>\s*«|»$", "", nota.cuerpo.split("\n", 1)[0]).strip()
    return Hallazgo(nota.id, int(d.get("pregunta") or 0), texto, d.get("fuente_id", ""),
                    next((e for e in nota.enlaces if e.startswith("fuente-")), ""), d.get("titulo_fuente", ""),
                    d.get("url", ""), bool(d.get("oficial")), d.get("articulo", ""), nota.titulo,
                    list(d.get("advertencias") or []))


def _url_valida(url: str) -> str:
    """Solo https a un nombre de dominio público (nada de IPs, localhost ni puertos raros)."""
    p = urlparse(str(url).strip())
    host = (p.hostname or "").lower()
    if p.scheme != "https" or not host or "." not in host or host.endswith((".local", ".internal", "localhost")):
        return ""
    try:
        ipaddress.ip_address(host)
        return ""
    except ValueError:
        pass
    if p.port not in (None, 443):
        return ""
    return p.geturl()


def _partes(markdown: str) -> list[Parte]:
    """Parte una página por artículos ("Artículo 14", "Art. 161 bis"); si no tiene, va entera."""
    cortes = list(re.finditer(r"(?im)^[\W_]*(art[íi]culo\s+\d+[\w°º]*(?:\s+(?:bis|ter))?)", markdown))
    partes = [Parte(" ".join(m.group(1).split()).capitalize(),
                    markdown[m.start():cortes[i + 1].start() if i + 1 < len(cortes) else len(markdown)].strip())
              for i, m in enumerate(cortes)]
    if cortes and cortes[0].start() > 200:
        partes.insert(0, Parte("Texto", markdown[:cortes[0].start()].strip()))
    return [Parte(re.sub(r"[°º]", "", p.articulo), p.texto) for p in partes] or [Parte("Texto", markdown.strip())]


class Investigador:
    def __init__(self, caso: Caso, investigacion: str, boveda: Any, *, cliente: Any, servicios: Any,
                 limites: Limites | None = None, emitir=lambda e: None, previos: list[Hallazgo] | None = None,
                 usar_croma: bool = True):
        self.caso, self.inv, self.boveda = caso, investigacion, boveda
        self.cliente, self.s, self.emitir = cliente, servicios, emitir
        self.limites = limites or Limites()
        self.registro = Registro()
        self.normativa = agente.Herramientas(self.registro, servicios)
        self.hallazgos: list[Hallazgo] = list(previos or [])
        self.usos: list[Uso] = []
        self.cuenta = {"busquedas": 0, "lecturas": 0, "revisiones": 0}
        self.consultas: set[str] = set()
        self.paginas: dict[str, str] = {}
        self._archivadas: dict[str, int] = {}  # fuente_id -> partes ya escritas en la bóveda
        self.revision: dict[str, Any] = {}
        self.listo = False
        con_web = _disponible(servicios, "firecrawl")
        con_croma = usar_croma and _disponible(servicios, "croma")
        if not (con_web or con_croma):
            raise ErrorFlujo("No hay fuentes configuradas: falta la llave de Firecrawl o de Croma.")
        croma = [h for h in agente.HERRAMIENTAS if h["name"] in ("buscar_norma", "leer_norma", "buscar_articulos")]
        self.herramientas = ([BUSCAR_WEB, LEER_PAGINA] if con_web else []) + (croma if con_croma else []) + [
            GUARDAR_HALLAZGO, LEER_HALLAZGOS, REVISAR_SUFICIENCIA]

    # ---------- herramientas ----------

    def buscar_web(self, consulta: str) -> tuple[str, bool]:
        consulta = " ".join(str(consulta).split())[:200]
        if not consulta:
            return "Escribe una consulta.", True
        if normalizar(consulta) in self.consultas:
            return "Ya buscaste eso. Lee alguno de los resultados o busca otra cosa.", True
        if self.cuenta["busquedas"] >= self.limites.busquedas:
            return "Se acabó el presupuesto de búsquedas. Lee lo que tienes o llama revisar_suficiencia.", True
        resultados = self.s.firecrawl_search(consulta, limit=6, location=self.caso.pais or "")  # si falla, no cuenta
        self.cuenta["busquedas"] += 1
        self.consultas.add(normalizar(consulta))
        filas, oficiales = [], 0
        for i, r in enumerate(resultados[:6], 1):
            url = _url_valida(r.get("url", ""))
            if not url:
                continue
            es_oficial = oficial(url)
            oficiales += es_oficial
            filas.append({"n": i, "titulo": caja.neutralizar(str(r.get("title") or ""))[:160], "url": url,
                          "dominio": (urlparse(url).hostname or "").removeprefix("www."), "oficial": es_oficial,
                          "extracto": caja.neutralizar(" ".join(str(r.get("description") or "").split()))[:300]})
        self.emitir(Evento("investigador", "busqueda",
                           f"Buscó «{consulta}»: {len(filas)} resultado(s), {oficiales} oficial(es).",
                           {"consulta": consulta, "resultados": filas}, hito=True))
        if not filas:
            return "Sin resultados. Prueba con otras palabras o con menos palabras.", False
        return caja.delimitar(json.dumps(filas, ensure_ascii=False), "resultados"), False

    def leer_pagina(self, url: str, desde: int = 0) -> tuple[str, bool]:
        url = _url_valida(url)
        if not url:
            return "Solo se leen direcciones https de sitios públicos.", True
        if url not in self.paginas:
            if self.cuenta["lecturas"] >= self.limites.lecturas:
                return "Se acabó el presupuesto de lecturas. Archiva lo que tienes o llama revisar_suficiencia.", True
            datos = self.s.firecrawl_scrape(url) or {}  # si falla, no cuenta
            self.cuenta["lecturas"] += 1
            texto = str(datos.get("markdown") or "")
            if len(texto) < 200:
                return "La página no trajo texto legible. Prueba con otro resultado.", True
            self.paginas[url] = texto
            titulo = " ".join(str((datos.get("metadata") or {}).get("title") or url).split())[:200]
            fuente = self.registro.agregar(Fuente(f"web:{url}", titulo, url, _partes(texto)))
            self._archivar_fuente(fuente)
            self.emitir(Evento("investigador", "lectura",
                               f"Leyó {fuente.titulo} ({'oficial' if fuente.oficial else 'no oficial'}).",
                               {"url": url, "titulo": fuente.titulo, "oficial": fuente.oficial}, hito=True))
        fuente = self.registro.get(f"web:{url}")
        partes, total, siguiente = [], 0, None
        for i, p in enumerate(fuente.partes[max(0, int(desde or 0)):], max(0, int(desde or 0))):
            if total + len(p.texto) > self.limites.max_caracteres_lectura and partes:
                siguiente = i
                break
            partes.append(Parte(p.articulo, caja.neutralizar(p.texto[:self.limites.max_caracteres_lectura]),
                                p.derogada))
            total += len(partes[-1].texto)
        if not partes:
            return "No hay más texto en esa página.", True
        extra = f"\n(La página sigue: llama leer_pagina con desde={siguiente}.)" if siguiente is not None else ""
        if not fuente.oficial:
            extra += "\n(Fuente NO oficial: archívala solo si no hay una oficial que diga lo mismo.)"
        return agente._documento(fuente, partes, extra), False

    def guardar_hallazgo(self, fuente_id: str, pregunta: int, texto_citado: str, articulo: str = "",
                         nota: str = "") -> tuple[str, bool]:
        try:
            pregunta = int(pregunta)
        except (TypeError, ValueError):
            pregunta = 0
        if not 1 <= pregunta <= len(self.caso.preguntas):
            return f"pregunta debe ser un número entre 1 y {len(self.caso.preguntas)}.", True
        fuente = self.registro.get(str(fuente_id))
        if fuente is None:
            return "Solo puedes archivar texto de una fuente que leíste en esta investigación (usa su fuente_id).", True
        cita = {"fuente_id": fuente.fuente_id, "articulo": articulo, "texto_citado": texto_citado}
        r = verificar_cita(cita, self.registro)
        if not r.ok and r.articulo_real:  # el texto existe, solo el artículo estaba mal: el código lo corrige
            r = verificar_cita({**cita, "articulo": r.articulo_real}, self.registro)
        if not r.ok:
            return (f"No lo archivé: {r.motivo}. Copia el texto literal de la fuente, de 8 a 60 palabras "
                    "seguidas, sin cambiar palabras."), True
        texto = " ".join(str(texto_citado).split())
        repetido = next((h for h in self.hallazgos if h.fuente_id == fuente.fuente_id
                         and normalizar(h.texto) == normalizar(texto)), None)
        if repetido:
            return f"Ya estaba archivado como {repetido.id}.", False
        nota_fuente = self._archivar_fuente(fuente)
        nota = caja.limpiar_salida(" ".join(str(nota).split()))[:160]
        articulo_real = r.articulo_real if r.articulo_real not in ("", "Texto") else ""
        nuevo_id = self.boveda.nuevo_id(self.inv, "hallazgo")
        id_pregunta = f"{codigo(self.inv)}-p{pregunta}"
        cuerpo = "\n".join([f"> «{texto}»", "", f"Fuente: {fuente.titulo} ({fuente.url})",
                            f"Artículo: {articulo_real}" if articulo_real else "", f"Responde a: P{pregunta}",
                            *(f"Advertencia: {a}" for a in r.advertencias)])
        self.boveda.guardar(nuevo_id, "hallazgo", nota or texto[:80], cuerpo, [id_pregunta, nota_fuente], self.inv,
                            {"pregunta": pregunta, "fuente_id": fuente.fuente_id, "url": fuente.url,
                             "titulo_fuente": fuente.titulo, "oficial": fuente.oficial, "articulo": articulo_real,
                             "advertencias": r.advertencias})
        h = Hallazgo(nuevo_id, pregunta, texto, fuente.fuente_id, nota_fuente, fuente.titulo, fuente.url,
                     fuente.oficial, articulo_real, nota, list(r.advertencias))
        self.hallazgos.append(h)
        self.emitir(Evento("investigador", "hallazgo",
                           f"Hallazgo {h.id} para P{pregunta} en {h.dominio or h.titulo_fuente}"
                           f"{'' if h.oficial else ' (no oficial)'}: «{texto[:160]}»", h.a_dict(), hito=True))
        return f"Archivado como {nuevo_id} (responde a P{pregunta}).", False

    def leer_hallazgos(self) -> tuple[str, bool]:
        if not self.hallazgos:
            return "Todavía no hay hallazgos archivados.", False
        filas = [{"id": h.id, "pregunta": f"P{h.pregunta}", "fuente": h.titulo_fuente, "oficial": h.oficial,
                  "articulo": h.articulo, "texto": h.texto[:400]} for h in self.hallazgos]
        return caja.delimitar(json.dumps(filas, ensure_ascii=False), "hallazgos"), False

    def revisar_suficiencia(self, comentario: str = "") -> tuple[str, bool]:
        self.cuenta["revisiones"] += 1
        if not self.hallazgos:
            if self.cuenta["revisiones"] >= self.limites.revisiones + 1:
                self.listo = True
                return "Sin hallazgos y sin presupuesto: la investigación termina.", False
            return "Todavía no archivaste ningún hallazgo. Busca, lee y archiva antes de revisar.", True
        self.revision = evaluar_suficiencia(self.caso, self.hallazgos, cliente=self.cliente, usos=self.usos)
        sin_presupuesto = (self.cuenta["revisiones"] >= self.limites.revisiones
                           or (self.cuenta["busquedas"] >= self.limites.busquedas
                               and self.cuenta["lecturas"] >= self.limites.lecturas))
        faltan = "; ".join(self.revision["faltantes"]) or "más respaldo para la duda original"
        if self.revision["suficiente"]:
            self.listo = True
            self.emitir(Evento("revisor", "suficiente", f"Revisión: suficiente. {self.revision['motivo']}",
                               self.revision, voz="Con lo que encontramos ya se puede responder tu duda. "
                                                  "Ahora estamos armando el resultado."))
            return "Suficiente. La investigación terminó: no llames más herramientas.", False
        if sin_presupuesto:
            self.listo = True
            self.emitir(Evento("revisor", "vacios", f"Revisión: quedan vacíos ({faltan}); sin presupuesto.",
                               self.revision, voz="Encontramos parte de lo que buscábamos. Lo que falte te lo "
                                                  "dejaremos anotado como pregunta abierta."))
            return "Se acabó el presupuesto. La investigación terminó: no llames más herramientas.", False
        self.emitir(Evento("revisor", "faltante", f"Revisión: falta {faltan}.", self.revision, hito=True))
        return f"Todavía no alcanza. Falta: {faltan}. Busca eso en concreto y vuelve a revisar.", False

    def ejecutar(self, nombre: str, args: dict[str, Any]) -> tuple[str, bool]:
        propias = {"buscar_web": self.buscar_web, "leer_pagina": self.leer_pagina,
                   "guardar_hallazgo": self.guardar_hallazgo, "leer_hallazgos": self.leer_hallazgos,
                   "revisar_suficiencia": self.revisar_suficiencia}
        try:
            if nombre in propias:
                return propias[nombre](**args)
            if nombre in ("buscar_norma", "leer_norma", "buscar_articulos"):
                texto, error = self.normativa.ejecutar(nombre, args)
                if not error and nombre == "leer_norma":
                    self.cuenta["lecturas"] += 1
                    self.emitir(Evento("investigador", "lectura", f"Leyó la norma {args.get('norm_id')} en Ley Chile.",
                                       {"norm_id": args.get("norm_id")}, hito=True))
                return texto, error
            return f"Herramienta desconocida: {nombre}", True
        except ServiceError as exc:
            self.emitir(Evento("investigador", "falla", f"Una fuente no respondió ({exc.service})."))
            return f"La fuente no respondió ({exc.service}). Prueba con otra herramienta u otra página.", True
        except (TypeError, ValueError) as exc:
            return f"Argumentos inválidos: {exc}", True

    # ---------- bóveda ----------

    def _archivar_fuente(self, fuente: Fuente) -> str:
        nota_id = id_fuente(fuente.fuente_id)
        if self._archivadas.get(fuente.fuente_id) == len(fuente.partes):
            return nota_id  # ya está en la bóveda tal cual: no se reescribe
        self._archivadas[fuente.fuente_id] = len(fuente.partes)
        texto = "\n\n".join(f"## {p.articulo}\n\n{p.texto}" for p in fuente.partes)
        self.boveda.guardar(nota_id, "fuente", fuente.titulo, f"URL: {fuente.url}\n\n{texto}",
                            datos={"url": fuente.url, "oficial": fuente.oficial, "fuente_id": fuente.fuente_id,
                                   "descargada": fuente.descargada, "hash": fuente.hash, "derogada": fuente.derogada})
        return nota_id

    # ---------- loop ----------

    def correr(self) -> list[Hallazgo]:
        previos = len(self.hallazgos)
        mensaje = (caja.delimitar(self.caso.como_texto(), "caso") +
                   f"\n\nPresupuesto: {self.limites.busquedas} búsquedas, {self.limites.lecturas} lecturas y "
                   f"{self.limites.revisiones} revisiones de suficiencia.")
        if previos:
            mensaje += f"\nYa hay {previos} hallazgos archivados en esta investigación (usa leer_hallazgos)."
        mensajes: list[dict[str, Any]] = [{"role": "user", "content": mensaje + "\nEmpieza."}]
        self.emitir(Evento("investigador", "inicio", "El investigador empezó a buscar fuentes.",
                           {"preguntas": self.caso.preguntas}))
        recordado = False
        for _ in range(self.limites.pasos):
            r, uso = pedir(self.cliente, "investigador", mensajes, herramientas=self.herramientas,
                           limpiar_contexto=LIMPIEZA)
            self.usos.append(uso)
            mensajes.append({"role": "assistant", "content": r.content})  # completo: el thinking vuelve intacto
            usos = [b for b in r.content if getattr(b, "type", "") == "tool_use"]
            if not usos:
                if recordado:
                    break
                recordado = True
                mensajes.append({"role": "user", "content": "Si ya tienes lo necesario, llama revisar_suficiencia. "
                                                            "Si no, sigue buscando."})
                continue
            resultados = []
            for b in usos:
                texto, error = self.ejecutar(b.name, dict(b.input or {}))
                resultados.append({"type": "tool_result", "tool_use_id": b.id, "content": texto, "is_error": error})
            mensajes.append({"role": "user", "content": resultados})
            if self.listo:
                break
        if not self.listo and self.hallazgos and not self.revision:  # se acabaron los pasos sin revisar
            self.revision = evaluar_suficiencia(self.caso, self.hallazgos, cliente=self.cliente, usos=self.usos)
        self.emitir(Evento("investigador", "fin",
                           f"Investigación terminada: {len(self.hallazgos)} hallazgo(s), {self.cuenta['busquedas']} "
                           f"búsqueda(s) y {self.cuenta['lecturas']} lectura(s).", dict(self.cuenta)))
        return self.hallazgos


def _disponible(servicios: Any, nombre: str) -> bool:
    funcion = getattr(servicios, "disponible", None)
    return bool(funcion(nombre)) if callable(funcion) else True


def lista_hallazgos(hallazgos: list[Hallazgo]) -> str:
    return "\n\n".join(
        f"[{h.id}] Responde a P{h.pregunta} · Fuente: {h.titulo_fuente} ({h.dominio}, "
        f"{'oficial' if h.oficial else 'NO oficial'}){' · ' + h.articulo if h.articulo else ''}"
        f"{' · ' + '; '.join(h.advertencias) if h.advertencias else ''}\n«{h.texto}»" for h in hallazgos)


def evaluar_suficiencia(caso: Caso, hallazgos: list[Hallazgo], *, cliente: Any, usos: list[Uso]) -> dict[str, Any]:
    """Vuelve a la pregunta original con contexto limpio: solo el caso y los hallazgos, sin la conversación."""
    contenido = caja.delimitar(caso.como_texto(), "caso") + "\n\n" + caja.delimitar(lista_hallazgos(hallazgos),
                                                                                        "hallazgos")
    r, uso = pedir(cliente, "revisor", [{"role": "user", "content": contenido}], esquema=ESQUEMA_REVISION,
                   max_tokens=6000, sistema="suficiencia")
    usos.append(uso)
    d = json_de(r)
    return {"suficiente": bool(d.get("suficiente")),
            "por_pregunta": [p for p in d.get("por_pregunta") or [] if isinstance(p, dict)],
            "faltantes": [caja.limpiar_salida(str(f))[:200] for f in d.get("faltantes") or [] if str(f).strip()][:3],
            "motivo": caja.limpiar_salida(str(d.get("motivo") or ""))[:300]}
