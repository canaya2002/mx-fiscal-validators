"""Interfaz de línea de comandos mx-validate."""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from collections.abc import Callable
from functools import partial
from pathlib import Path
from typing import Any, NoReturn

from . import __version__
from .models import ValidationResult
from .validators import (
    validate_clabe,
    validate_codigo_postal,
    validate_curp,
    validate_nss,
    validate_regimen_fiscal,
    validate_rfc,
    validate_uso_cfdi,
)

VALIDADORES: dict[str, Callable[[str], ValidationResult]] = {
    "rfc": validate_rfc,
    "curp": validate_curp,
    "clabe": validate_clabe,
    "nss": validate_nss,
    "cp": validate_codigo_postal,
    "regimen": validate_regimen_fiscal,
    "uso-cfdi": validate_uso_cfdi,
}

_DESCRIPCIONES = {
    "rfc": "RFC de persona física o moral",
    "curp": "Clave Única de Registro de Población",
    "clabe": "CLABE interbancaria",
    "nss": "número de seguridad social del IMSS",
    "cp": "código postal",
    "regimen": "régimen fiscal de CFDI 4.0",
    "uso-cfdi": "uso de CFDI 4.0",
}

_ENCABEZADOS = {
    "rfc": {"rfc"},
    "curp": {"curp"},
    "clabe": {"clabe"},
    "nss": {"nss"},
    "cp": {"cp", "codigo_postal", "código postal", "codigopostal"},
    "regimen": {"regimen", "regimen_fiscal", "regimenfiscalreceptor", "régimen fiscal"},
    "uso-cfdi": {"uso", "uso_cfdi", "usocfdi", "uso-cfdi", "uso cfdi"},
}


class InputError(Exception):
    """La entrada no se pudo leer o no tiene el formato esperado."""


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        print(f"{self.prog}: error: {message}", file=sys.stderr)
        raise SystemExit(1)


def build_parser() -> Parser:
    comun = Parser(add_help=False)
    comun.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="imprime los resultados en JSON",
    )

    parser = Parser(
        prog="mx-validate",
        description="Valida identificadores fiscales y bancarios de México sin conexión.",
        parents=[comun],
    )
    parser.add_argument("--version", action="version", version=f"mx-validate {__version__}")
    sub = parser.add_subparsers(dest="tipo", metavar="TIPO", required=True)

    for tipo, descripcion in _DESCRIPCIONES.items():
        sp = sub.add_parser(
            tipo,
            parents=[comun],
            help=descripcion,
            description=f"Valida {descripcion}. Si no se indican valores, lee la entrada estándar.",
        )
        sp.add_argument("valores", nargs="*", metavar="VALOR", help="uno o más valores")
        sp.add_argument(
            "-f",
            "--csv",
            metavar="ARCHIVO",
            help="CSV UTF-8 de una sola columna; usa - para leer un CSV desde la entrada estándar",
        )
        sp.add_argument(
            "--skip-header",
            action="store_true",
            help="omite la primera fila no vacía del CSV, cualquiera que sea su contenido",
        )
        if tipo == "rfc":
            sp.add_argument(
                "--no-check-digit",
                action="store_true",
                help="no revisa el dígito verificador del RFC",
            )
        if tipo in ("regimen", "uso-cfdi"):
            sp.add_argument(
                "--tipo-persona",
                choices=["fisica", "moral"],
                help="revisa la compatibilidad con el tipo de persona",
            )
        if tipo == "uso-cfdi":
            sp.add_argument("--regimen", help="revisa la compatibilidad con este régimen fiscal")
    return parser


def _read_csv(text: str, tipo: str, skip_header: bool) -> list[tuple[int, str]]:
    rows: list[tuple[int, str]] = []
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff"), newline=""), strict=True)
    first = True
    try:
        for row in reader:
            if not row:
                continue
            if len(row) > 1:
                raise InputError(
                    f"Línea {reader.line_num}: el CSV debe tener una sola columna; "
                    f"se encontraron {len(row)}."
                )
            value = row[0]
            if first:
                first = False
                if skip_header or value.strip().lower() in _ENCABEZADOS[tipo]:
                    continue
            rows.append((reader.line_num, value))
    except csv.Error as exc:
        raise InputError(f"Línea {reader.line_num}: CSV mal formado ({exc}).") from exc
    return rows


def _read_stdin() -> str:
    buffer = getattr(sys.stdin, "buffer", None)
    if buffer is not None:
        data: bytes = buffer.read()
        return data.decode("utf-8-sig")
    return sys.stdin.read().lstrip("\ufeff")


def _load(args: argparse.Namespace, parser: Parser) -> list[tuple[int | None, str]]:
    if args.valores and args.csv is not None:
        parser.error("indica valores o un archivo CSV, no ambos.")
    if args.skip_header and args.csv is None:
        parser.error("--skip-header requiere --csv.")
    if args.valores:
        return [(None, v) for v in args.valores]

    if args.csv is not None:
        text = _read_stdin() if args.csv == "-" else Path(args.csv).read_text(encoding="utf-8-sig")
        return list(_read_csv(text, args.tipo, args.skip_header))

    if sys.stdin is None or sys.stdin.isatty():
        parser.error("indica al menos un valor, un archivo --csv o datos por la entrada estándar.")
    lineas: list[tuple[int | None, str]] = []
    for numero, linea in enumerate(_read_stdin().splitlines(), start=1):
        if linea.strip():
            lineas.append((numero, linea))
    return lineas


def _validator(args: argparse.Namespace) -> Callable[[str], ValidationResult]:
    if args.tipo == "rfc":
        return partial(validate_rfc, check_digit=not args.no_check_digit)
    if args.tipo == "regimen":
        return partial(validate_regimen_fiscal, tipo_persona=args.tipo_persona)
    if args.tipo == "uso-cfdi":
        return partial(
            validate_uso_cfdi, tipo_persona=args.tipo_persona, regimen_fiscal=args.regimen
        )
    return VALIDADORES[args.tipo]


def _summary(result: ValidationResult) -> str:
    d = result.details
    if "banco" in d:
        banco = d["banco_nombre"] or "banco fuera del catálogo incluido"
        return f"{banco} ({d['banco']}), plaza {d['plaza']}"
    if "tipo_persona" in d:
        if d["es_generico"]:
            return (
                "RFC genérico de público en general"
                if d["generico"] == "publico_en_general"
                else "RFC genérico de extranjero"
            )
        return "persona física" if d["tipo_persona"] == "fisica" else "persona moral"
    if "fecha_nacimiento" in d:
        return f"{d['fecha_nacimiento']}, {d['sexo_descripcion']}, {d['entidad_nombre']}"
    if "descripcion" in d:
        return str(d["descripcion"])
    return ""


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        entradas = _load(args, parser)
    except (InputError, OSError, UnicodeError) as exc:
        print(f"mx-validate: {exc}", file=sys.stderr)
        return 1

    if not entradas:
        print("mx-validate: no se recibió ningún valor para validar.", file=sys.stderr)
        return 1

    validar = _validator(args)
    resultados: list[dict[str, Any]] = []
    for linea, valor in entradas:
        result = validar(valor)
        item: dict[str, Any] = {"tipo": args.tipo}
        if linea is not None:
            item["linea"] = linea
        item.update(result.to_dict())
        resultados.append(item)

        if not getattr(args, "json", False):
            prefijo = f"línea {linea}: " if linea is not None else ""
            mostrado = result.normalized or "(vacío)"
            if result.is_valid:
                resumen = _summary(result)
                sufijo = f"  {resumen}" if resumen else ""
                print(f"{prefijo}OK        {mostrado}{sufijo}")
            else:
                print(f"{prefijo}INVALIDO  {mostrado}")
                for error in result.errors:
                    print(f"  {error}")

    todos_validos = all(item["is_valid"] for item in resultados)
    if getattr(args, "json", False):
        if len(args.valores) == 1:
            print(json.dumps(resultados[0], ensure_ascii=False, indent=2))
        else:
            print(json.dumps(resultados, ensure_ascii=False, indent=2))
    return 0 if todos_validos else 1


if __name__ == "__main__":
    raise SystemExit(main())
