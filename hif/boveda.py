"""Bóveda de investigaciones: Markdown con frontmatter y [[enlaces]], sin base de datos (#5 y #9).

Cada investigación es una carpeta y cada nota un archivo .md que Obsidian abre tal cual: la vista de grafo de Obsidian
sale gratis. Los archivos son la fuente de verdad; el grafo se arma leyéndolos, así que siempre se puede reconstruir.

    data/boveda/                              (HIF_BOVEDA para cambiarla; está en .gitignore)
      fuentes/fuente-3fa2c1d0.md              páginas leídas: públicas, compartidas entre investigaciones
      investigaciones/inv-20261205-7f3a9c/
        7f3a9c-caso.md                        lo que entendió el agente de contexto (sin RUT, correos ni teléfonos)
        7f3a9c-p1.md ...                      preguntas de investigación
        7f3a9c-h1.md ...                      hallazgos: texto literal verificado, con enlace a su fuente y su pregunta
        7f3a9c-entrega.md                     resultado, fuentes y seguimiento

Seguridad: los id se validan (solo [a-z0-9-]) y ninguna ruta sale de la bóveda; la escritura es atómica (archivo
temporal + os.replace) y cada nota guarda el SHA-256 de su cuerpo. El texto que viene de afuera no puede crear
enlaces: los `[[` de una página se neutralizan, así el grafo solo tiene los enlaces que escribió el código.

`Boveda` trabaja con archivos locales. `BovedaMCP` hace lo mismo a través del servidor MCP de la bóveda
(hif/servidor_boveda.py), que es como la usa el agente investigador. `abrir()` elige y cae a la local si el MCP falla.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import tempfile
import threading
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from hif import config
from hif.fuentes import normalizar

log = logging.getLogger("hif.boveda")

TIPOS = ("caso", "pregunta", "fuente", "hallazgo", "entrega")
MAX_TITULO = 200
MAX_CUERPO = 90_000
_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,90}$")
_INV = re.compile(r"^inv-\d{8}-[0-9a-f]{6}$")
_RESERVADAS = {"id", "tipo", "titulo", "investigacion", "creada", "enlaces", "sha256"}


class ErrorBoveda(ValueError):
    pass


def raiz_por_defecto() -> Path:
    return Path(os.environ.get("HIF_BOVEDA") or config.ROOT / "data" / "boveda")


def codigo(investigacion: str) -> str:
    """inv-20261205-7f3a9c -> 7f3a9c: prefijo de las notas de esa investigación."""
    return investigacion.rsplit("-", 1)[-1]


def id_fuente(fuente_id: str) -> str:
    """El id de nota de una fuente del registro: croma:276363 -> fuente-croma-276363; web:https://… -> fuente-<sha8>."""
    if fuente_id.startswith("croma:") and fuente_id[6:].isdigit():
        return f"fuente-croma-{fuente_id[6:]}"
    return "fuente-" + hashlib.sha256(fuente_id.encode()).hexdigest()[:8]


def _sha(texto: str) -> str:
    return hashlib.sha256(texto.encode()).hexdigest()


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sin_enlaces(texto: str) -> str:
    return str(texto or "").replace("[[", "[​[").replace("]]", "]​]")


@dataclass
class Nota:
    id: str
    tipo: str
    titulo: str
    cuerpo: str = ""
    enlaces: list[str] = field(default_factory=list)
    investigacion: str = ""
    datos: dict[str, Any] = field(default_factory=dict)
    creada: str = ""
    sha256: str = ""

    def a_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def desde_dict(cls, d: dict[str, Any]) -> "Nota":
        return cls(**{k: d.get(k, v) for k, v in asdict(cls("", "", "")).items()})

    def a_markdown(self) -> str:
        cabecera = {"id": self.id, "tipo": self.tipo, "titulo": self.titulo, "investigacion": self.investigacion,
                    "creada": self.creada, "enlaces": [f"[[{e}]]" for e in self.enlaces], **self.datos,
                    "sha256": self.sha256}
        lineas = ["---", *(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in cabecera.items()), "---",
                  f"# {self.titulo}", "", self.cuerpo]
        if self.enlaces:
            lineas += ["", "Enlaces: " + " · ".join(f"[[{e}]]" for e in self.enlaces)]
        return "\n".join(lineas) + "\n"

    @classmethod
    def desde_markdown(cls, texto: str) -> "Nota":
        if not texto.startswith("---\n"):
            raise ErrorBoveda("la nota no tiene frontmatter")
        cabecera, _, resto = texto[4:].partition("\n---\n")
        meta: dict[str, Any] = {}
        for linea in cabecera.splitlines():
            clave, _, valor = linea.partition(": ")
            try:
                meta[clave.strip()] = json.loads(valor)
            except ValueError:
                meta[clave.strip()] = valor.strip()
        cuerpo = resto.split("\n", 2)[2] if resto.startswith("# ") and resto.count("\n") >= 2 else resto
        enlaces = [re.sub(r"^\[\[|\]\]$", "", e) for e in meta.get("enlaces") or []]
        cuerpo = cuerpo.rstrip("\n")
        if enlaces:  # la línea de enlaces la escribe a_markdown; no es parte del cuerpo
            cuerpo = re.sub(r"\n*Enlaces: [^\n]*$", "", cuerpo)
        cuerpo = cuerpo.strip("\n")
        return cls(meta.get("id", ""), meta.get("tipo", ""), meta.get("titulo", ""), cuerpo, enlaces,
                   meta.get("investigacion", ""), {k: v for k, v in meta.items() if k not in _RESERVADAS},
                   meta.get("creada", ""), meta.get("sha256", ""))

    @property
    def integra(self) -> bool:
        """El cuerpo no cambió desde que se escribió (se editó a mano o se corrompió)."""
        return not self.sha256 or self.sha256 == _sha(self.cuerpo)


class Boveda:
    def __init__(self, raiz: str | Path | None = None):
        self.raiz = Path(raiz or raiz_por_defecto()).resolve()
        self._candado = threading.Lock()

    # ---------- rutas ----------

    def _carpeta(self, investigacion: str) -> Path:
        if not _INV.match(investigacion or ""):
            raise ErrorBoveda(f"id de investigación inválido: {investigacion!r}")
        return self.raiz / "investigaciones" / investigacion

    def _ruta(self, nota_id: str) -> Path:
        if not _ID.match(nota_id or ""):
            raise ErrorBoveda(f"id de nota inválido: {nota_id!r}")
        if nota_id.startswith("fuente-"):
            ruta = self.raiz / "fuentes" / f"{nota_id}.md"
        else:
            carpetas = list((self.raiz / "investigaciones").glob(f"inv-*-{nota_id.split('-')[0]}"))
            if not carpetas:
                raise ErrorBoveda(f"no hay investigación para la nota {nota_id!r}")
            ruta = carpetas[0] / f"{nota_id}.md"
        if self.raiz not in ruta.resolve().parents:
            raise ErrorBoveda("ruta fuera de la bóveda")
        return ruta

    # ---------- escritura ----------

    def crear_investigacion(self, titulo: str = "") -> str:
        investigacion = f"inv-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(3)}"
        self._carpeta(investigacion).mkdir(parents=True, exist_ok=False)
        log.info("investigación %s creada (%s)", investigacion, titulo[:60])
        return investigacion

    def nuevo_id(self, investigacion: str, tipo: str) -> str:
        """Siguiente id libre: <código>-p1, <código>-h3; para caso y entrega es fijo."""
        prefijo = codigo(investigacion)
        if tipo in ("caso", "entrega"):
            return f"{prefijo}-{tipo}"
        letra = {"pregunta": "p", "hallazgo": "h"}.get(tipo)
        if not letra:
            raise ErrorBoveda(f"tipo sin id secuencial: {tipo}")
        usados = [int(m.group(1)) for p in self._carpeta(investigacion).glob(f"{prefijo}-{letra}*.md")
                  if (m := re.fullmatch(rf"{prefijo}-{letra}(\d+)", p.stem))]
        return f"{prefijo}-{letra}{max(usados, default=0) + 1}"

    def guardar(self, nota_id: str, tipo: str, titulo: str, cuerpo: str = "", enlaces: list[str] | tuple = (),
                investigacion: str = "", datos: dict[str, Any] | None = None) -> Nota:
        if tipo not in TIPOS:
            raise ErrorBoveda(f"tipo inválido: {tipo}")
        if (tipo == "fuente") != nota_id.startswith("fuente-"):
            raise ErrorBoveda("las fuentes, y solo ellas, llevan id fuente-…")
        if tipo != "fuente":
            self._carpeta(investigacion)
            if not nota_id.startswith(codigo(investigacion) + "-"):
                raise ErrorBoveda("la nota no pertenece a esa investigación")
        enlaces = [e for e in dict.fromkeys(enlaces) if _ID.match(e) and e != nota_id]
        extra = {k: v for k, v in (datos or {}).items() if k not in _RESERVADAS and re.fullmatch(r"[a-z_]{1,30}", k)}
        cuerpo = _sin_enlaces(cuerpo)[:MAX_CUERPO].strip()
        nota = Nota(nota_id, tipo, " ".join(_sin_enlaces(titulo).split())[:MAX_TITULO] or nota_id, cuerpo, enlaces,
                    "" if tipo == "fuente" else investigacion, json.loads(json.dumps(extra, default=str)), _ahora(),
                    _sha(cuerpo))
        ruta = self._ruta(nota_id) if tipo == "fuente" else self._carpeta(investigacion) / f"{nota_id}.md"
        ruta.parent.mkdir(parents=True, exist_ok=True)
        with self._candado:
            previa = self._leer_ruta(ruta)
            if previa:
                nota.creada = previa.creada
            fd, temporal = tempfile.mkstemp(dir=ruta.parent, prefix=".tmp-", suffix=".md")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as f:
                    f.write(nota.a_markdown())
                os.replace(temporal, ruta)
            except BaseException:
                Path(temporal).unlink(missing_ok=True)
                raise
        return nota

    def borrar_investigacion(self, investigacion: str) -> bool:
        """Borra la carpeta de la investigación. Las fuentes (páginas públicas) quedan para otras investigaciones."""
        carpeta = self._carpeta(investigacion)
        if not carpeta.is_dir():
            return False
        shutil.rmtree(carpeta)
        return True

    # ---------- lectura ----------

    @staticmethod
    def _leer_ruta(ruta: Path) -> Nota | None:
        try:
            return Nota.desde_markdown(ruta.read_text(encoding="utf-8"))
        except (OSError, ErrorBoveda):
            return None

    def leer(self, nota_id: str) -> Nota | None:
        try:
            return self._leer_ruta(self._ruta(nota_id))
        except ErrorBoveda:
            return None

    def notas(self, investigacion: str, tipo: str = "") -> list[Nota]:
        carpeta = self._carpeta(investigacion)
        notas = [n for p in sorted(carpeta.glob("*.md"), key=_orden) if (n := self._leer_ruta(p))]
        return [n for n in notas if not tipo or n.tipo == tipo]

    def investigaciones(self) -> list[dict[str, Any]]:
        salida = []
        for carpeta in sorted((self.raiz / "investigaciones").glob("inv-*"), reverse=True):
            caso = self._leer_ruta(carpeta / f"{codigo(carpeta.name)}-caso.md")
            salida.append({"id": carpeta.name, "titulo": caso.titulo if caso else carpeta.name,
                           "creada": caso.creada if caso else "", "notas": len(list(carpeta.glob("*.md")))})
        return salida

    def buscar(self, texto: str, investigacion: str = "", limite: int = 10) -> list[dict[str, Any]]:
        """Búsqueda simple sobre título y cuerpo (sin índice: los archivos son pocos y la fuente de verdad)."""
        buscado = normalizar(texto)
        if not buscado:
            return []
        rutas = (self._carpeta(investigacion).glob("*.md") if investigacion
                 else (self.raiz / "investigaciones").glob("*/*.md"))
        salida = []
        for ruta in sorted(rutas, key=_orden):
            nota = self._leer_ruta(ruta)
            if not nota:
                continue
            cuerpo = normalizar(nota.cuerpo)
            if buscado in normalizar(nota.titulo) or buscado in cuerpo:
                i = max(0, cuerpo.find(buscado) - 80)
                salida.append({"id": nota.id, "tipo": nota.tipo, "titulo": nota.titulo,
                               "fragmento": cuerpo[i:i + 240]})
            if len(salida) >= limite:
                break
        return salida

    def grafo(self, investigacion: str) -> dict[str, list[dict[str, Any]]]:
        """Nodos (notas de la investigación y las fuentes que enlazan) y aristas (sus [[enlaces]])."""
        notas = {n.id: n for n in self.notas(investigacion)}
        for n in list(notas.values()):
            for e in n.enlaces:
                if e not in notas and (fuente := self.leer(e)):
                    notas[e] = fuente
        nodos = [{"id": n.id, "tipo": n.tipo, "titulo": n.titulo, "oficial": n.datos.get("oficial"),
                  "url": n.datos.get("url", "")} for n in notas.values()]
        aristas = [{"de": n.id, "a": e} for n in notas.values() for e in n.enlaces if e in notas]
        return {"nodos": nodos, "aristas": aristas}

    def exportar(self, investigacion: str) -> str:
        """Toda la investigación en un solo Markdown, para descargarla."""
        partes = [n.a_markdown() for n in self.notas(investigacion)]
        fuentes = {e for n in self.notas(investigacion) for e in n.enlaces if e.startswith("fuente-")}
        partes += [f.a_markdown() for e in sorted(fuentes) if (f := self.leer(e))]
        return "\n\n".join(partes)


def _orden(ruta: Path) -> tuple:
    """caso, preguntas, hallazgos (en orden numérico) y entrega al final."""
    nombre = ruta.stem.split("-", 1)[-1]
    m = re.fullmatch(r"([ph])(\d+)", nombre)
    grupo = {"caso": 0, "p": 1, "h": 2, "entrega": 4}.get(m.group(1) if m else nombre, 3)
    return grupo, int(m.group(2)) if m else 0, ruta.name


class BovedaMCP:
    """La misma interfaz que `Boveda`, pero cada operación va al servidor MCP de la bóveda (hif/servidor_boveda.py)."""

    def __init__(self, servicios: Any = None):
        from hif import mcp
        self.s = servicios or mcp
        self.raiz = raiz_por_defecto().resolve()

    def _llamar(self, herramienta: str, **args: Any) -> Any:
        r = self.s.call("boveda", herramienta, args)
        return self.s.datos(r)

    def crear_investigacion(self, titulo: str = "") -> str:
        return self._llamar("crear_investigacion", titulo=titulo)["id"]

    def nuevo_id(self, investigacion: str, tipo: str) -> str:
        return self._llamar("nuevo_id", investigacion=investigacion, tipo=tipo)["id"]

    def guardar(self, nota_id: str, tipo: str, titulo: str, cuerpo: str = "", enlaces: list[str] | tuple = (),
                investigacion: str = "", datos: dict[str, Any] | None = None) -> Nota:
        return Nota.desde_dict(self._llamar("guardar_nota", nota_id=nota_id, tipo=tipo, titulo=titulo, cuerpo=cuerpo,
                                            enlaces=list(enlaces), investigacion=investigacion, datos=datos or {}))

    def leer(self, nota_id: str) -> Nota | None:
        d = self._llamar("leer_nota", nota_id=nota_id)
        return Nota.desde_dict(d) if d.get("id") else None

    def notas(self, investigacion: str, tipo: str = "") -> list[Nota]:
        return [Nota.desde_dict(d) for d in self._llamar("notas", investigacion=investigacion, tipo=tipo)["notas"]]

    def buscar(self, texto: str, investigacion: str = "", limite: int = 10) -> list[dict[str, Any]]:
        return self._llamar("buscar_notas", texto=texto, investigacion=investigacion, limite=limite)["resultados"]

    def grafo(self, investigacion: str) -> dict[str, list[dict[str, Any]]]:
        return self._llamar("grafo", investigacion=investigacion)


def abrir(usar_mcp: bool | None = None) -> Boveda | BovedaMCP:
    """La bóveda por MCP (lo normal) o, si el servidor no levanta o HIF_BOVEDA_MCP=0, la local."""
    if usar_mcp is None:
        usar_mcp = os.environ.get("HIF_BOVEDA_MCP", "1") != "0"
    if usar_mcp:
        try:
            from hif import mcp
            if "guardar_nota" in mcp.herramientas("boveda"):
                return BovedaMCP()
            log.warning("el servidor MCP de la bóveda no trae herramientas de escritura; uso la local")
        except Exception as exc:  # noqa: BLE001  (cualquier falla del MCP cae a la bóveda local)
            log.warning("bóveda por MCP no disponible (%s); uso la local", exc)
    return Boveda()
