from __future__ import annotations

import json
import unicodedata
from collections.abc import Callable
from typing import Any, cast

import pytest

import mx_fiscal_validators as mx
from mx_fiscal_validators import ValidationResult, validators

# Todos los valores particulares de estas pruebas son ficticios.
# Los dos RFC genéricos son los publicados por el SAT.

RFC_FISICA = "PRUE900101AB0"
RFC_MORAL = "EMP150620A19"
CURP = "PEPR900101HDFRRR09"
CLABE = "012180000000000002"
NSS = "12345678903"


def rfc(base: str) -> str:
    return base + mx.rfc_check_digit(base)


def curp(base: str) -> str:
    return base + mx.curp_check_digit(base)


@pytest.mark.parametrize(
    ("entrada", "esperado"),
    [
        (" xaxx010101000 ", "XAXX010101000"),
        ("prue-900101-ab0", RFC_FISICA),
        ("PRUE 900101 AB0", RFC_FISICA),
        ("ñu&a-000229-z95", "ÑU&A000229Z95"),
        (unicodedata.normalize("NFD", "ñu&a000229z95"), "ÑU&A000229Z95"),
        ("\t012\u00a0180\n", "012180"),
        ("", ""),
        ("ß", "ß"),
        ("ı", "ı"),
    ],
)
def test_normalize(entrada: str, esperado: str) -> None:
    assert mx.normalize(entrada) == esperado
    assert mx.normalize(esperado) == esperado


def test_normalize_rechaza_otros_tipos() -> None:
    with pytest.raises(TypeError, match="cadena de texto"):
        mx.normalize(cast(str, 123))


VALIDADORES: list[tuple[Callable[[str], ValidationResult], Callable[[str], bool], str, str]] = [
    (mx.validate_rfc, mx.is_valid_rfc, RFC_FISICA, "El RFC"),
    (mx.validate_curp, mx.is_valid_curp, CURP, "La CURP"),
    (mx.validate_clabe, mx.is_valid_clabe, CLABE, "La CLABE"),
    (mx.validate_nss, mx.is_valid_nss, NSS, "El NSS"),
    (mx.validate_codigo_postal, mx.is_valid_codigo_postal, "01000", "El código postal"),
    (mx.validate_regimen_fiscal, mx.is_valid_regimen_fiscal, "601", "El régimen fiscal"),
    (mx.validate_uso_cfdi, mx.is_valid_uso_cfdi, "G01", "El uso del CFDI"),
]


@pytest.mark.parametrize(("validar", "booleano", "valor", "sujeto"), VALIDADORES)
def test_contrato_comun(
    validar: Callable[[str], ValidationResult],
    booleano: Callable[[str], bool],
    valor: str,
    sujeto: str,
) -> None:
    correcto = validar(valor)
    assert correcto.is_valid
    assert correcto.normalized == valor
    assert correcto.errors == ()
    assert booleano(valor.lower())

    for vacio in ("", "   ", "---"):
        r = validar(vacio)
        assert not r.is_valid
        assert r.normalized == ""
        assert sujeto.lower() in r.errors[0].lower()
        assert r.details == {}
        assert not booleano(vacio)

    otros: tuple[object, ...] = (None, 1000, b"abc", 1.5, [])
    for otro in otros:
        r = validar(cast(str, otro))
        assert not r.is_valid
        assert "cadena de texto" in r.errors[0]


def test_serializacion() -> None:
    r = mx.validate_rfc("XAXX010101000")
    data = json.loads(json.dumps(r.to_dict()))
    assert data["is_valid"] is True
    assert data["errors"] == []
    assert mx.validate_rfc("abc").to_dict()["errors"] == list(mx.validate_rfc("abc").errors)


@pytest.mark.parametrize(
    ("valor", "tipo"),
    [
        ("XAXX010101000", "publico_en_general"),
        ("XEXX010101000", "extranjero"),
        (" xexx-010101-000 ", "extranjero"),
    ],
)
def test_rfc_genericos(valor: str, tipo: str) -> None:
    r = mx.validate_rfc(valor)
    assert r.is_valid
    assert r.details["es_generico"] is True
    assert r.details["tipo_persona"] == "generico"
    assert r.details["generico"] == tipo


def test_rfc_genericos_no_extienden_la_excepcion() -> None:
    assert not mx.is_valid_rfc("XAXX010101001")
    assert not mx.is_valid_rfc("XEXX010101009")


@pytest.mark.parametrize(
    ("valor", "tipo"),
    [
        (RFC_FISICA, "fisica"),
        (RFC_MORAL, "moral"),
        ("ÑU&A000229Z95", "fisica"),
        ("A&B991231X16", "moral"),
        ("PRUE900103A2A", "fisica"),
    ],
)
def test_rfc_validos(valor: str, tipo: str) -> None:
    r = mx.validate_rfc(valor)
    assert r.is_valid, r.errors
    assert r.details["tipo_persona"] == tipo
    assert r.details["es_generico"] is False
    assert r.details["digito_verificador"] == valor[-1]


def test_rfc_detalles() -> None:
    assert mx.validate_rfc(RFC_MORAL).details == {
        "tipo_persona": "moral",
        "es_generico": False,
        "generico": None,
        "iniciales": "EMP",
        "fecha_aammdd": "150620",
        "homoclave": "A1",
        "digito_verificador": "9",
    }


@pytest.mark.parametrize("base", ["PRUE000229AB", "PRUE200229AB", "PRUE960229AB", "EMP240229A1"])
def test_rfc_bisiestos(base: str) -> None:
    assert mx.is_valid_rfc(rfc(base))


@pytest.mark.parametrize(
    "fecha", ["210229", "900431", "901301", "900001", "900100", "900132", "900230"]
)
def test_rfc_fechas_inexistentes(fecha: str) -> None:
    r = mx.validate_rfc(rfc("PRUE" + fecha + "AB"))
    assert not r.is_valid
    assert any("no existe en el calendario" in e for e in r.errors)


@pytest.mark.parametrize("valor", ["PRUE900101", "EMP150620", "PRUE900101AB00", "A"])
def test_rfc_longitud(valor: str) -> None:
    r = mx.validate_rfc(valor)
    assert not r.is_valid
    assert "13 caracteres" in r.errors[0]


@pytest.mark.parametrize(
    ("valor", "mensaje"),
    [
        ("PR1E900101AB0", "primeros 4"),
        ("PRUE9001A1AB0", "seis dígitos"),
        ("PRUE900101ÑB0", "homoclave"),
        ("PRUE900101AB_", "último carácter"),
        ("PRUE900101AB1", "dígito verificador es incorrecto"),
        ("EMP150620A10", "dígito verificador es incorrecto"),
        ("ßRUE900101AB0", "primeros 4"),
        ("PRUE٩٠٠١٠١AB0", "seis dígitos"),
    ],
)
def test_rfc_errores(valor: str, mensaje: str) -> None:
    r = mx.validate_rfc(valor)
    assert not r.is_valid
    assert any(mensaje in e for e in r.errors), r.errors


@pytest.mark.parametrize("palabra", sorted(validators.RFC_PALABRAS_INCONVENIENTES))
def test_rfc_palabras_inconvenientes(palabra: str) -> None:
    valor = rfc(palabra + "850101AB")
    r = mx.validate_rfc(valor)
    assert not r.is_valid
    assert len(r.errors) == 1
    assert "palabra inconveniente" in r.errors[0]
    assert mx.is_valid_rfc(rfc(palabra[:3] + "X850101AB"))


def test_rfc_moral_no_aplica_lista_de_personas_fisicas() -> None:
    assert mx.is_valid_rfc(rfc("PED850101AB"))


def test_rfc_omitir_digito() -> None:
    assert mx.is_valid_rfc("PRUE900101AB1", check_digit=False)
    assert not mx.is_valid_rfc("PRUE900231AB1", check_digit=False)
    assert not mx.is_valid_rfc("PRUE900101ABB", check_digit=False)


@pytest.mark.parametrize(
    ("valor", "fecha", "sexo", "entidad"),
    [
        (CURP, "1990-01-01", "H", "Ciudad de México"),
        ("PEPR000229MJCRRRA8", "2000-02-29", "M", "Jalisco"),
        ("PEPR150615XNEBCDA9", "2015-06-15", "X", "Nacido en el extranjero"),
        ("PEPR960229HDFRRR90", "1996-02-29", "H", "Ciudad de México"),
    ],
)
def test_curp_validas(valor: str, fecha: str, sexo: str, entidad: str) -> None:
    r = mx.validate_curp(valor)
    assert r.is_valid, r.errors
    assert r.details["fecha_nacimiento"] == fecha
    assert r.details["sexo"] == sexo
    assert r.details["entidad_nombre"] == entidad


def test_curp_catalogo_completo() -> None:
    assert len(mx.ENTIDADES) == 33
    for clave in mx.ENTIDADES:
        assert mx.is_valid_curp(curp("PEPR900101H" + clave + "RRR0"))


@pytest.mark.parametrize(
    ("base", "mensaje"),
    [
        ("1EPR900101HDFRRR0", "posiciones 1 a 4"),
        ("PBPR900101HDFRRR0", "posiciones 1 a 4"),
        ("ÑEPR900101HDFRRR0", "no usa la letra Ñ"),
        ("PEPR9002A1HDFRRR0", "seis dígitos"),
        ("PEPR900230HDFRRR0", "no existe en el calendario"),
        ("PEPR000229HDFRRR0", "no existe en el calendario"),
        ("PEPR991231HDFRRRZ", "posterior a hoy"),
        ("PEPR900101FDFRRR0", "sexo"),
        ("PEPR900101HZZRRR0", "entidad federativa"),
        ("PEPR900101HDFARR0", "consonantes"),
        ("PEPR900101HDFRRR_", "posición 17"),
    ],
)
def test_curp_errores(base: str, mensaje: str) -> None:
    valor = base + "0" if "_" in base else curp(base)
    r = mx.validate_curp(valor)
    assert not r.is_valid
    assert any(mensaje in e for e in r.errors), r.errors


@pytest.mark.parametrize("valor", [CURP[:-1], CURP + "0"])
def test_curp_longitud(valor: str) -> None:
    assert "18 caracteres" in mx.validate_curp(valor).errors[0]


def test_curp_digito() -> None:
    assert "dígito verificador" in mx.validate_curp(CURP[:-1] + "8").errors[0]
    r = mx.validate_curp(CURP[:-1] + "A")
    assert any("último carácter" in e for e in r.errors)


@pytest.mark.parametrize(
    ("valor", "banco", "nombre", "plaza"),
    [
        # CLABEs ficticias. En la primera:
        # 1*7 + 2*1 + 1*3 + (8*7 mod 10) = 7 + 2 + 3 + 6 = 18 -> control 2.
        (CLABE, "012", "BBVA México", "180"),
        # 2*1 + 1*7 + 1*7 = 16 -> control 4.
        ("002010000000000014", "002", "Banamex", "010"),
        ("072180123456789014", "072", "Banorte", "180"),
        ("000000000000000000", "000", None, "000"),
        ("999180000000000002", "999", None, "180"),
    ],
)
def test_clabe_validas(valor: str, banco: str, nombre: str | None, plaza: str) -> None:
    r = mx.validate_clabe(valor)
    assert r.is_valid, r.errors
    assert r.details["banco"] == banco
    assert r.details["banco_nombre"] == nombre
    assert r.details["plaza"] == plaza
    assert r.details["cuenta"] == valor[6:17]
    assert r.details["digito_control"] == valor[-1]


@pytest.mark.parametrize("posicion", range(18))
def test_clabe_detecta_cambio_de_un_digito(posicion: int) -> None:
    # Multiplicar por 3, 7 o 1 es invertible módulo 10.
    nuevo = str((int(CLABE[posicion]) + 1) % 10)
    alterada = CLABE[:posicion] + nuevo + CLABE[posicion + 1 :]
    r = mx.validate_clabe(alterada)
    assert not r.is_valid
    assert "dígito de control" in r.errors[0]


@pytest.mark.parametrize("valor", [NSS, "01999012345", "00000000000", "12-3456-7890-3"])
def test_nss_validos(valor: str) -> None:
    assert mx.is_valid_nss(valor)


def test_nss_detalles_y_error() -> None:
    assert mx.validate_nss(NSS).details == {
        "subdelegacion": "12",
        "anio_registro": "34",
        "anio_nacimiento": "56",
        "consecutivo": "7890",
        "digito_verificador": "3",
    }
    r = mx.validate_nss("12345678904")
    assert not r.is_valid
    assert "se esperaba «3»" in r.errors[0]


@pytest.mark.parametrize("valor", ["01000", "06600", "44100", "99999", " 010-00 "])
def test_cp_validos(valor: str) -> None:
    r = mx.validate_codigo_postal(valor)
    assert r.is_valid
    assert r.details == {"codigo_postal": mx.normalize(valor)}


@pytest.mark.parametrize("valor", ["00000", "00001", "00999"])
def test_cp_fuera_de_rango(valor: str) -> None:
    r = mx.validate_codigo_postal(valor)
    assert not r.is_valid
    assert "fuera del rango" in r.errors[0]


@pytest.mark.parametrize(
    "validar",
    [mx.validate_clabe, mx.validate_nss, mx.validate_codigo_postal],
)
@pytest.mark.parametrize(
    ("valor", "mensaje"),
    [
        ("123", "dígitos; se recibieron 3"),
        ("1234567890123456789", "debe tener"),
        ("12A45", "solo puede contener dígitos"),
        ("１２３４５", "solo puede contener dígitos"),
        ("+1000", "solo puede contener dígitos"),
    ],
)
def test_numericos_invalidos(
    validar: Callable[[str], ValidationResult], valor: str, mensaje: str
) -> None:
    r = validar(valor)
    assert not r.is_valid
    assert mensaje in r.errors[0]


@pytest.mark.parametrize(
    ("funcion", "valor"),
    [
        (mx.rfc_check_digit, "ABC"),
        (mx.rfc_check_digit, "PRUE900101A_"),
        (mx.curp_check_digit, "ABC"),
        (mx.curp_check_digit, "_________________"),
        (mx.clabe_check_digit, "123"),
        (mx.clabe_check_digit, "0121800000000000A"),
        (mx.nss_check_digit, "123"),
        (mx.nss_check_digit, "123456789A"),
    ],
)
def test_calculo_rechaza_bases_invalidas(funcion: Callable[[str], str], valor: str) -> None:
    with pytest.raises(ValueError):
        funcion(valor)


@pytest.mark.parametrize("tipo", ["fisica", "física", "moral", " MORAL "])
def test_catalogos_todos_los_regimenes(tipo: str) -> None:
    esperado = tipo.strip().lower().replace("í", "i")
    assert len(mx.REGIMENES_FISCALES) == 19
    for codigo, datos in mx.REGIMENES_FISCALES.items():
        assert mx.is_valid_regimen_fiscal(codigo)
        aplica = datos.fisica if esperado == "fisica" else datos.moral
        assert mx.is_valid_regimen_fiscal(codigo, tipo_persona=tipo) is aplica


def test_compatibilidad_regimenes() -> None:
    assert mx.validate_regimen_fiscal("626").details == {
        "codigo": "626",
        "descripcion": "Régimen Simplificado de Confianza",
        "fisica": True,
        "moral": True,
    }
    assert (
        "no aplica a personas físicas"
        in mx.validate_regimen_fiscal("601", tipo_persona="fisica").errors[0]
    )
    assert (
        "no aplica a personas morales"
        in mx.validate_regimen_fiscal("612", tipo_persona="moral").errors[0]
    )
    assert "no existe" in mx.validate_regimen_fiscal("602").errors[0]
    assert not mx.is_valid_regimen_fiscal("60")


@pytest.mark.parametrize(
    ("uso", "tipo", "regimen", "valido"),
    [
        ("g03", "fisica", "626", True),
        ("G03", "moral", "601", True),
        ("D01", "fisica", "605", True),
        ("D01", "moral", None, False),
        ("D01", "fisica", "626", False),
        ("CN01", "fisica", "605", True),
        ("CN01", None, "612", False),
        ("S01", "moral", "601", True),
        ("CP01", None, None, True),
        ("G01", "fisica", "601", False),
    ],
)
def test_uso_cfdi(uso: str, tipo: str | None, regimen: str | None, valido: bool) -> None:
    r = mx.validate_uso_cfdi(uso, tipo_persona=tipo, regimen_fiscal=regimen)
    assert r.is_valid is valido, r.errors
    assert mx.is_valid_uso_cfdi(uso, tipo_persona=tipo, regimen_fiscal=regimen) is valido


def test_uso_cfdi_errores() -> None:
    assert "no existe" in mx.validate_uso_cfdi("P01").errors[0]
    r = mx.validate_uso_cfdi("G01", regimen_fiscal="999")
    assert not r.is_valid
    assert "999" in r.errors[0]
    r = mx.validate_uso_cfdi("G01", regimen_fiscal=cast(str, 601))
    assert not r.is_valid
    assert "cadena de texto" in r.errors[0]


def test_integridad_catalogos() -> None:
    assert len(mx.USOS_CFDI) == 24
    for uso in mx.USOS_CFDI.values():
        assert isinstance(uso.regimenes, tuple)
        assert len(uso.regimenes) > 0
        assert set(uso.regimenes) <= set(mx.REGIMENES_FISCALES)


@pytest.mark.parametrize("tipo", ["empresa", "", 1])
def test_tipo_persona_incorrecto(tipo: Any) -> None:
    with pytest.raises(ValueError, match="tipo_persona"):
        mx.validate_regimen_fiscal("601", tipo_persona=tipo)
    with pytest.raises(ValueError, match="tipo_persona"):
        mx.validate_uso_cfdi("G01", tipo_persona=tipo)
