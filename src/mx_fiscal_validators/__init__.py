"""Validación local de identificadores fiscales y bancarios de México."""

__version__ = "0.1.0"

from .catalogs import REGIMENES_FISCALES, USOS_CFDI
from .models import ValidationResult
from .validators import (
    BANCOS,
    ENTIDADES,
    clabe_check_digit,
    curp_check_digit,
    is_valid_clabe,
    is_valid_codigo_postal,
    is_valid_curp,
    is_valid_nss,
    is_valid_regimen_fiscal,
    is_valid_rfc,
    is_valid_uso_cfdi,
    normalize,
    nss_check_digit,
    rfc_check_digit,
    validate_clabe,
    validate_codigo_postal,
    validate_curp,
    validate_nss,
    validate_regimen_fiscal,
    validate_rfc,
    validate_uso_cfdi,
)

__all__ = [
    "BANCOS",
    "ENTIDADES",
    "REGIMENES_FISCALES",
    "USOS_CFDI",
    "ValidationResult",
    "__version__",
    "clabe_check_digit",
    "curp_check_digit",
    "is_valid_clabe",
    "is_valid_codigo_postal",
    "is_valid_curp",
    "is_valid_nss",
    "is_valid_regimen_fiscal",
    "is_valid_rfc",
    "is_valid_uso_cfdi",
    "normalize",
    "nss_check_digit",
    "rfc_check_digit",
    "validate_clabe",
    "validate_codigo_postal",
    "validate_curp",
    "validate_nss",
    "validate_regimen_fiscal",
    "validate_rfc",
    "validate_uso_cfdi",
]
