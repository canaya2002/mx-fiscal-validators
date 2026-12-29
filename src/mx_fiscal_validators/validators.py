"""Validadores locales de identificadores fiscales y bancarios de México."""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from typing import Any

from .catalogs import REGIMENES_FISCALES, USOS_CFDI
from .models import ValidationResult

RFC_GENERICOS = {
    "XAXX010101000": "publico_en_general",
    "XEXX010101000": "extranjero",
}

RFC_PALABRAS_INCONVENIENTES = frozenset(
    [
        "BUEI",
        "BUEY",
        "CACA",
        "CACO",
        "CAGA",
        "CAGO",
        "CAKA",
        "CAKO",
        "COGE",
        "COJA",
        "COJE",
        "COJI",
        "COJO",
        "CULO",
        "FETO",
        "GUEY",
        "JOTO",
        "KACA",
        "KACO",
        "KAGA",
        "KAGO",
        "KAKA",
        "KOGE",
        "KOJO",
        "KULO",
        "MAME",
        "MAMO",
        "MEAR",
        "MEAS",
        "MEON",
        "MION",
        "MOCO",
        "MULA",
        "PEDA",
        "PEDO",
        "PENE",
        "PUTA",
        "PUTO",
        "QULO",
        "RATA",
        "RUIN",
    ]
)

ENTIDADES = {
    "AS": "Aguascalientes",
    "BC": "Baja California",
    "BS": "Baja California Sur",
    "CC": "Campeche",
    "CL": "Coahuila",
    "CM": "Colima",
    "CS": "Chiapas",
    "CH": "Chihuahua",
    "DF": "Ciudad de México",
    "DG": "Durango",
    "GT": "Guanajuato",
    "GR": "Guerrero",
    "HG": "Hidalgo",
    "JC": "Jalisco",
    "MC": "México",
    "MN": "Michoacán",
    "MS": "Morelos",
    "NT": "Nayarit",
    "NL": "Nuevo León",
    "OC": "Oaxaca",
    "PL": "Puebla",
    "QT": "Querétaro",
    "QR": "Quintana Roo",
    "SP": "San Luis Potosí",
    "SL": "Sinaloa",
    "SR": "Sonora",
    "TC": "Tabasco",
    "TS": "Tamaulipas",
    "TL": "Tlaxcala",
    "VZ": "Veracruz",
    "YN": "Yucatán",
    "ZS": "Zacatecas",
    "NE": "Nacido en el extranjero",
}

BANCOS = {
    "002": "Banamex",
    "006": "Bancomext",
    "009": "Banobras",
    "012": "BBVA México",
    "014": "Santander",
    "019": "Banjército",
    "021": "HSBC",
    "030": "Banco del Bajío",
    "036": "Inbursa",
    "042": "Mifel",
    "044": "Scotiabank",
    "058": "Banregio",
    "059": "Invex",
    "062": "Afirme",
    "072": "Banorte",
    "127": "Banco Azteca",
    "130": "Compartamos Banco",
    "132": "Multiva",
    "137": "BanCoppel",
    "166": "Banco del Bienestar",
    "646": "STP",
}

SEXOS = {"H": "Hombre", "M": "Mujer", "X": "No binario"}

_RFC_TABLA = "0123456789ABCDEFGHIJKLMN&OPQRSTUVWXYZ Ñ"
_CURP_TABLA = "0123456789ABCDEFGHIJKLMNÑOPQRSTUVWXYZ"
_MAYUSCULAS = str.maketrans("abcdefghijklmnopqrstuvwxyzñ", "ABCDEFGHIJKLMNOPQRSTUVWXYZÑ")
_SEPARADORES = re.compile(r"[\s-]+")
_CONSONANTES_CURP = "BCDFGHJKLMNPQRSTVWXYZ"


def normalize(value: str) -> str:
    """Quita espacios y guiones y convierte a mayúsculas.

    Solo convierte las letras a-z y la ñ, para que caracteres como «ß» no se
    transformen en letras válidas. Une la ñ escrita como n más tilde combinable.
    No rellena ceros: los identificadores deben pasarse como texto.
    """
    if not isinstance(value, str):
        raise TypeError("El valor debe ser una cadena de texto.")
    return _SEPARADORES.sub("", unicodedata.normalize("NFC", value)).translate(_MAYUSCULAS)


def _input(value: object, sujeto: str) -> tuple[str, ValidationResult | None]:
    if not isinstance(value, str):
        return "", ValidationResult(
            False,
            "",
            (f"{sujeto} debe ser una cadena de texto; los números pierden los ceros iniciales.",),
        )
    normal = normalize(value)
    if not normal:
        adjetivo = "vacía" if sujeto.startswith("La ") else "vacío"
        return "", ValidationResult(False, "", (f"{sujeto} está {adjetivo}.",))
    return normal, None


def _result(value: str, errors: list[str], details: dict[str, Any]) -> ValidationResult:
    if errors:
        return ValidationResult(False, value, tuple(errors), {})
    return ValidationResult(True, value, (), details)


def _digits(value: str) -> bool:
    return re.fullmatch("[0-9]+", value) is not None


def _numeric(value: object, sujeto: str, length: int) -> tuple[str, ValidationResult | None]:
    normal, error = _input(value, sujeto)
    if error:
        return normal, error
    if not _digits(normal):
        return normal, ValidationResult(
            False, normal, (f"{sujeto} solo puede contener dígitos del 0 al 9.",)
        )
    if len(normal) != length:
        return normal, ValidationResult(
            False,
            normal,
            (f"{sujeto} debe tener {length} dígitos; se recibieron {len(normal)}.",),
        )
    return normal, None


def _calendar_date(year: int, raw: str) -> date | None:
    try:
        return date(year, int(raw[2:4]), int(raw[4:6]))
    except ValueError:
        return None


def _check(
    value: str, expected: str, errors: list[str], nombre: str = "dígito verificador"
) -> None:
    if value[-1] != expected:
        errors.append(
            f"El {nombre} es incorrecto: se recibió «{value[-1]}» y se esperaba «{expected}»."
        )


def rfc_check_digit(base: str) -> str:
    """Calcula el dígito verificador de un RFC al que le falta el último carácter."""
    normal = normalize(base)
    if len(normal) not in (11, 12):
        raise ValueError("La base del RFC debe tener 11 caracteres (persona moral) o 12 (física).")
    if any(c not in _RFC_TABLA for c in normal):
        raise ValueError("El RFC contiene caracteres no válidos.")
    padded = " " + normal if len(normal) == 11 else normal
    total = sum(_RFC_TABLA.index(c) * (13 - i) for i, c in enumerate(padded))
    resto = (11 - total % 11) % 11
    return "A" if resto == 10 else str(resto)


def curp_check_digit(base: str) -> str:
    """Calcula el dígito verificador de los primeros 17 caracteres de una CURP."""
    normal = normalize(base)
    if len(normal) != 17:
        raise ValueError("La base de la CURP debe tener 17 caracteres.")
    if any(c not in _CURP_TABLA for c in normal):
        raise ValueError("La CURP contiene caracteres no válidos.")
    total = sum(_CURP_TABLA.index(c) * (18 - i) for i, c in enumerate(normal))
    return str((10 - total % 10) % 10)


def clabe_check_digit(base: str) -> str:
    """Calcula el dígito de control de los primeros 17 dígitos de una CLABE."""
    normal = normalize(base)
    if len(normal) != 17 or not _digits(normal):
        raise ValueError("La base de la CLABE debe tener 17 dígitos.")
    pesos = (3, 7, 1)
    total = sum((int(c) * pesos[i % 3]) % 10 for i, c in enumerate(normal))
    return str((10 - total % 10) % 10)


def nss_check_digit(base: str) -> str:
    """Calcula con Luhn el dígito verificador de los primeros 10 dígitos de un NSS."""
    normal = normalize(base)
    if len(normal) != 10 or not _digits(normal):
        raise ValueError("La base del NSS debe tener 10 dígitos.")
    total = 0
    for i, c in enumerate(reversed(normal)):
        n = int(c)
        if i % 2 == 0:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return str((10 - total % 10) % 10)


def validate_rfc(value: str, *, check_digit: bool = True) -> ValidationResult:
    """Valida un RFC de persona física o moral.

    Con check_digit=False se omite el dígito verificador. Esto sirve para
    conservar RFC antiguos que el SAT asignó sin seguir el algoritmo.
    """
    v, error = _input(value, "El RFC")
    if error:
        return error
    if v in RFC_GENERICOS:
        return ValidationResult(
            True,
            v,
            (),
            {
                "tipo_persona": "generico",
                "es_generico": True,
                "generico": RFC_GENERICOS[v],
                "iniciales": v[:4],
                "fecha_aammdd": v[4:10],
                "homoclave": v[10:12],
                "digito_verificador": v[12],
            },
        )
    if len(v) not in (12, 13):
        return ValidationResult(
            False,
            v,
            (
                "El RFC debe tener 13 caracteres para persona física o 12 para persona moral, "
                f"con homoclave; se recibieron {len(v)}.",
            ),
        )

    n = len(v) - 9
    iniciales, fecha, homoclave, final = v[:n], v[n : n + 6], v[-3:-1], v[-1]
    errors: list[str] = []
    if not re.fullmatch("[A-ZÑ&]+", iniciales):
        errors.append(
            f"Los primeros {n} caracteres del RFC deben ser letras de la A a la Z, Ñ o &."
        )
    if not _digits(fecha):
        errors.append("La fecha del RFC debe tener seis dígitos con formato AAMMDD.")
    elif _calendar_date(2000 + int(fecha[:2]), fecha) is None:
        errors.append(f"La fecha «{fecha}» del RFC no existe en el calendario.")
    if not re.fullmatch("[A-Z0-9]{2}", homoclave):
        errors.append(
            "La homoclave del RFC debe tener dos caracteres: letras de la A a la Z o dígitos."
        )
    if not re.fullmatch("[0-9A]", final):
        errors.append("El último carácter del RFC debe ser un dígito o la letra A.")
    if n == 4 and iniciales in RFC_PALABRAS_INCONVENIENTES:
        errors.append(
            f"El RFC empieza con una palabra inconveniente («{iniciales}»); "
            "el SAT sustituye la cuarta letra por X."
        )

    if check_digit and all(c in _RFC_TABLA for c in v[:-1]):
        _check(v, rfc_check_digit(v[:-1]), errors)

    return _result(
        v,
        errors,
        {
            "tipo_persona": "fisica" if n == 4 else "moral",
            "es_generico": False,
            "generico": None,
            "iniciales": iniciales,
            "fecha_aammdd": fecha,
            "homoclave": homoclave,
            "digito_verificador": final,
        },
    )


def validate_curp(value: str) -> ValidationResult:
    """Valida la estructura, la fecha, el sexo, la entidad y el dígito de una CURP."""
    v, error = _input(value, "La CURP")
    if error:
        return error
    if len(v) != 18:
        return ValidationResult(
            False, v, (f"La CURP debe tener 18 caracteres; se recibieron {len(v)}.",)
        )

    errors: list[str] = []
    if "Ñ" in v:
        errors.append("La CURP no usa la letra Ñ; en su lugar lleva X.")
    if not re.fullmatch("[A-Z][AEIOUX][A-Z]{2}", v[:4]):
        errors.append(
            "Las posiciones 1 a 4 de la CURP deben ser letras, y la segunda debe ser una vocal o X."
        )

    raw = v[4:10]
    nacimiento: date | None = None
    if not re.fullmatch("[0-9A-Z]", v[16]):
        errors.append(
            "La posición 17 de la CURP debe ser un dígito (siglo XX) "
            "o una letra de la A a la Z (siglo XXI)."
        )
    if not _digits(raw):
        errors.append("La fecha de la CURP debe tener seis dígitos con formato AAMMDD.")
    else:
        siglo = 1900 if _digits(v[16]) else 2000
        nacimiento = _calendar_date(siglo + int(raw[:2]), raw)
        if nacimiento is None:
            errors.append(f"La fecha «{raw}» de la CURP no existe en el calendario.")
        elif nacimiento > date.today():
            errors.append(
                f"La fecha de nacimiento {nacimiento.isoformat()} de la CURP es posterior a hoy."
            )

    if v[10] not in SEXOS:
        errors.append(f"El sexo de la CURP debe ser H, M o X; se recibió «{v[10]}».")
    if v[11:13] not in ENTIDADES:
        errors.append(f"La entidad federativa «{v[11:13]}» de la CURP no existe.")
    if any(c not in _CONSONANTES_CURP for c in v[13:16]):
        errors.append("Las posiciones 14 a 16 de la CURP deben ser consonantes internas.")

    if not _digits(v[17]):
        errors.append("El último carácter de la CURP debe ser un dígito.")
    if all(c in _CURP_TABLA for c in v[:17]):
        _check(v, curp_check_digit(v[:17]), errors)

    return _result(
        v,
        errors,
        {
            "fecha_nacimiento": nacimiento.isoformat() if nacimiento else None,
            "sexo": v[10],
            "sexo_descripcion": SEXOS.get(v[10]),
            "entidad": v[11:13],
            "entidad_nombre": ENTIDADES.get(v[11:13]),
            "digito_verificador": v[17],
        },
    )


def validate_clabe(value: str) -> ValidationResult:
    """Valida una CLABE y extrae banco, plaza y número de cuenta."""
    v, error = _numeric(value, "La CLABE", 18)
    if error:
        return error
    errors: list[str] = []
    _check(v, clabe_check_digit(v[:17]), errors, "dígito de control")
    return _result(
        v,
        errors,
        {
            "banco": v[:3],
            "banco_nombre": BANCOS.get(v[:3]),
            "plaza": v[3:6],
            "cuenta": v[6:17],
            "digito_control": v[17],
        },
    )


def validate_nss(value: str) -> ValidationResult:
    """Valida un número de seguridad social del IMSS con el algoritmo de Luhn."""
    v, error = _numeric(value, "El NSS", 11)
    if error:
        return error
    errors: list[str] = []
    _check(v, nss_check_digit(v[:10]), errors)
    return _result(
        v,
        errors,
        {
            "subdelegacion": v[:2],
            "anio_registro": v[2:4],
            "anio_nacimiento": v[4:6],
            "consecutivo": v[6:10],
            "digito_verificador": v[10],
        },
    )


def validate_codigo_postal(value: str) -> ValidationResult:
    """Valida que un código postal tenga cinco dígitos entre 01000 y 99999."""
    v, error = _numeric(value, "El código postal", 5)
    if error:
        return error
    if int(v) < 1000:
        return ValidationResult(
            False, v, (f"El código postal «{v}» está fuera del rango 01000–99999.",)
        )
    return ValidationResult(True, v, (), {"codigo_postal": v})


def _person_type(tipo_persona: str | None) -> str | None:
    if tipo_persona is None:
        return None
    if isinstance(tipo_persona, str):
        t = tipo_persona.strip().lower().replace("í", "i")
        if t in ("fisica", "moral"):
            return t
    raise ValueError("tipo_persona debe ser «fisica», «moral» o None.")


def _check_person(
    codigo: str, tipo: str | None, fisica: bool, moral: bool, nombre: str, errors: list[str]
) -> None:
    if tipo == "fisica" and not fisica:
        errors.append(f"El {nombre} {codigo} no aplica a personas físicas.")
    elif tipo == "moral" and not moral:
        errors.append(f"El {nombre} {codigo} no aplica a personas morales.")


def validate_regimen_fiscal(value: str, *, tipo_persona: str | None = None) -> ValidationResult:
    """Valida una clave de c_RegimenFiscal de CFDI 4.0."""
    tipo = _person_type(tipo_persona)
    v, error = _input(value, "El régimen fiscal")
    if error:
        return error
    regimen = REGIMENES_FISCALES.get(v)
    if regimen is None:
        return ValidationResult(
            False,
            v,
            (f"El régimen fiscal «{v}» no existe en el catálogo c_RegimenFiscal de CFDI 4.0.",),
        )
    errors: list[str] = []
    _check_person(v, tipo, regimen.fisica, regimen.moral, "régimen fiscal", errors)
    return _result(
        v,
        errors,
        {
            "codigo": v,
            "descripcion": regimen.descripcion,
            "fisica": regimen.fisica,
            "moral": regimen.moral,
        },
    )


def validate_uso_cfdi(
    value: str, *, tipo_persona: str | None = None, regimen_fiscal: str | None = None
) -> ValidationResult:
    """Valida una clave de c_UsoCFDI de CFDI 4.0 y su compatibilidad opcional."""
    tipo = _person_type(tipo_persona)
    v, error = _input(value, "El uso del CFDI")
    if error:
        return error
    uso = USOS_CFDI.get(v)
    if uso is None:
        return ValidationResult(
            False, v, (f"El uso del CFDI «{v}» no existe en el catálogo c_UsoCFDI de CFDI 4.0.",)
        )
    errors: list[str] = []
    _check_person(v, tipo, uso.fisica, uso.moral, "uso del CFDI", errors)
    if regimen_fiscal is not None:
        regimen = validate_regimen_fiscal(regimen_fiscal, tipo_persona=tipo)
        errors.extend(regimen.errors)
        if regimen.normalized in REGIMENES_FISCALES and regimen.normalized not in uso.regimenes:
            errors.append(
                f"El uso del CFDI {v} no es compatible con el régimen fiscal {regimen.normalized}."
            )
    return _result(
        v,
        errors,
        {
            "codigo": v,
            "descripcion": uso.descripcion,
            "fisica": uso.fisica,
            "moral": uso.moral,
            "regimenes": list(uso.regimenes),
        },
    )


def is_valid_rfc(value: str, *, check_digit: bool = True) -> bool:
    return validate_rfc(value, check_digit=check_digit).is_valid


def is_valid_curp(value: str) -> bool:
    return validate_curp(value).is_valid


def is_valid_clabe(value: str) -> bool:
    return validate_clabe(value).is_valid


def is_valid_nss(value: str) -> bool:
    return validate_nss(value).is_valid


def is_valid_codigo_postal(value: str) -> bool:
    return validate_codigo_postal(value).is_valid


def is_valid_regimen_fiscal(value: str, *, tipo_persona: str | None = None) -> bool:
    return validate_regimen_fiscal(value, tipo_persona=tipo_persona).is_valid


def is_valid_uso_cfdi(
    value: str, *, tipo_persona: str | None = None, regimen_fiscal: str | None = None
) -> bool:
    return validate_uso_cfdi(
        value, tipo_persona=tipo_persona, regimen_fiscal=regimen_fiscal
    ).is_valid
