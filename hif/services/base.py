"""Tipos compartidos por todos los clientes de servicios."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Status = Literal["ok", "missing", "skipped", "error"]


@dataclass(frozen=True)
class CheckResult:
    status: Status
    quota: str = ""  # créditos, caracteres o saldo restante, cuando el servicio lo informa
    detail: str = ""
