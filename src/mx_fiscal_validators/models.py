from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class ValidationResult:
    """Resultado de una validación.

    normalized contiene el valor limpio, incluso si es inválido.
    errors reúne los mensajes en español. details solo trae datos
    cuando el valor es válido.
    """

    is_valid: bool
    normalized: str
    errors: tuple[str, ...] = ()
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Devuelve una versión serializable a JSON."""
        data = asdict(self)
        data["errors"] = list(self.errors)
        return data
