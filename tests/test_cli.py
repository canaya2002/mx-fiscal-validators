from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from mx_fiscal_validators import __version__
from mx_fiscal_validators.cli import main


def stdin(monkeypatch: pytest.MonkeyPatch, texto: str) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(texto))


@pytest.mark.parametrize(
    ("args", "esperado"),
    [
        (["rfc", "XAXX010101000"], "público en general"),
        (["rfc", "XEXX010101000"], "extranjero"),
        (["rfc", "prue-900101-ab0"], "persona física"),
        (["rfc", "EMP150620A19"], "persona moral"),
        (["curp", "PEPR900101HDFRRR09"], "Ciudad de México"),
        (["clabe", "012180000000000002"], "BBVA México (012), plaza 180"),
        (["clabe", "999180000000000002"], "banco fuera del catálogo incluido"),
        (["nss", "12345678903"], "OK"),
        (["cp", "06600"], "06600"),
        (["regimen", "601", "--tipo-persona", "moral"], "General de Ley"),
        (["uso-cfdi", "g03", "--tipo-persona", "fisica", "--regimen", "626"], "Gastos en general"),
    ],
)
def test_valor_valido(args: list[str], esperado: str, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(args) == 0
    out = capsys.readouterr()
    assert "OK" in out.out
    assert esperado in out.out
    assert out.err == ""


def test_invalido(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["rfc", "PRUE900101AB1"]) == 1
    out = capsys.readouterr().out
    assert "INVALIDO" in out
    assert "dígito verificador" in out


def test_vacios_en_argumentos(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["cp", ""]) == 1
    assert "(vacío)" in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [
        ["--json", "rfc", "XAXX010101000"],
        ["rfc", "XAXX010101000", "--json"],
    ],
)
def test_json_individual(args: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert main(args) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["tipo"] == "rfc"
    assert data["is_valid"] is True
    assert data["normalized"] == "XAXX010101000"


def test_varios_argumentos(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["cp", "01000", "00000", "99999", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert [d["is_valid"] for d in data] == [True, False, True]


def test_stdin(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    stdin(monkeypatch, "XAXX010101000\n\n   \nXEXX010101000\n")
    assert main(["rfc", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [d["linea"] for d in data] == [1, 4]


def test_csv(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    archivo = tmp_path / "datos.csv"
    archivo.write_text('\nRFC\n"XAXX010101000"\n\nXEXX010101000\n""\n', encoding="utf-8-sig")
    assert main(["rfc", "--csv", str(archivo), "--json"]) == 1
    data: list[dict[str, Any]] = json.loads(capsys.readouterr().out)
    assert [d["is_valid"] for d in data] == [True, True, False]
    assert [d["linea"] for d in data] == [3, 5, 6]


def test_csv_sin_encabezado_y_encabezado_personalizado(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    archivo = tmp_path / "datos.csv"
    archivo.write_text("01000\n02000\n", encoding="utf-8")
    assert main(["cp", "-f", str(archivo)]) == 0
    assert "línea 1: OK" in capsys.readouterr().out

    archivo.write_text("postal\n01000\n", encoding="utf-8")
    assert main(["cp", "-f", str(archivo), "--skip-header", "--json"]) == 0
    assert len(json.loads(capsys.readouterr().out)) == 1


def test_csv_stdin(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    stdin(monkeypatch, "\ufeffcp\n01000\n")
    assert main(["cp", "--csv", "-", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["normalized"] == "01000"


@pytest.mark.parametrize(
    ("contenido", "mensaje"),
    [
        ("01000,02000\n", "una sola columna"),
        ('"01000\n', "CSV mal formado"),
        ("", "no se recibió"),
        ("cp\n", "no se recibió"),
    ],
)
def test_csv_errores(
    tmp_path: Path, contenido: str, mensaje: str, capsys: pytest.CaptureFixture[str]
) -> None:
    archivo = tmp_path / "datos.csv"
    archivo.write_text(contenido, encoding="utf-8")
    assert main(["cp", "-f", str(archivo)]) == 1
    out = capsys.readouterr()
    assert mensaje in out.err
    assert out.out == ""


def test_archivos_ilegibles(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["cp", "-f", str(tmp_path / "no-existe.csv")]) == 1
    archivo = tmp_path / "latin.csv"
    archivo.write_bytes("Ñ".encode("latin-1"))
    assert main(["rfc", "-f", str(archivo)]) == 1
    assert capsys.readouterr().err.count("mx-validate:") == 2


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["desconocido", "x"],
        ["cp", "01000", "--csv", "x.csv"],
        ["cp", "01000", "--skip-header"],
        ["regimen", "601", "--tipo-persona", "otra"],
    ],
)
def test_errores_de_uso(args: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 1
    assert capsys.readouterr().err


class Terminal(io.StringIO):
    def isatty(self) -> bool:
        return True


def test_sin_entrada(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(sys, "stdin", Terminal())
    with pytest.raises(SystemExit) as exc:
        main(["rfc"])
    assert exc.value.code == 1

    stdin(monkeypatch, "\n")
    assert main(["rfc"]) == 1
    assert "no se recibió" in capsys.readouterr().err


def test_rfc_sin_verificar_digito() -> None:
    assert main(["rfc", "PRUE900101AB1"]) == 1
    assert main(["rfc", "PRUE900101AB1", "--no-check-digit"]) == 0


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert __version__ in capsys.readouterr().out


def ejecutar(args: list[str], entrada: bytes) -> subprocess.CompletedProcess[bytes]:
    src = str(Path(__file__).resolve().parents[1] / "src")
    env = dict(os.environ, PYTHONPATH=src, PYTHONIOENCODING="utf-8")
    return subprocess.run(
        [sys.executable, "-m", "mx_fiscal_validators", *args],
        input=entrada,
        capture_output=True,
        env=env,
        check=False,
    )


def test_proceso_real() -> None:
    ok = ejecutar(["rfc", "--json"], "\ufeffñu&a000229z95\n".encode())
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout.decode("utf-8"))[0]["normalized"] == "ÑU&A000229Z95"

    malo = ejecutar(["nss"], b"12345678904\n")
    assert malo.returncode == 1

    codificacion = ejecutar(["rfc"], b"\xff\xfe")
    assert codificacion.returncode == 1
