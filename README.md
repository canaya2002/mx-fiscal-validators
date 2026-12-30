# mx-fiscal-validators

[![CI](https://github.com/canaya2002/mx-fiscal-validators/actions/workflows/ci.yml/badge.svg)](https://github.com/canaya2002/mx-fiscal-validators/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/mx-fiscal-validators.svg)](https://pypi.org/project/mx-fiscal-validators/)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Licencia MIT](https://img.shields.io/badge/licencia-MIT-green.svg)](https://github.com/canaya2002/mx-fiscal-validators/blob/main/LICENSE)

**Español** · [English below](#english)

Valida RFC, CURP, CLABE, NSS y códigos postales de México antes de guardar o facturar un registro. También revisa los catálogos de régimen fiscal y uso de CFDI 4.0. Funciona desde Python y desde la terminal, sin conexión y sin dependencias externas.

## Instalación

```bash
pip install mx-fiscal-validators
```

Requiere Python 3.9 o posterior. Desde el repositorio:

```bash
git clone https://github.com/canaya2002/mx-fiscal-validators.git
cd mx-fiscal-validators
pip install .
```

## Uso como librería

```python
from mx_fiscal_validators import (
    is_valid_rfc,
    normalize,
    validate_clabe,
    validate_curp,
    validate_rfc,
    validate_uso_cfdi,
)

normalize(" prue-900101-ab0 ")  # "PRUE900101AB0"
is_valid_rfc("XAXX010101000")  # True

resultado = validate_rfc("PRUE900101AB1")
print(resultado.is_valid)  # False
print(resultado.errors)
# ('El dígito verificador es incorrecto: se recibió «1» y se esperaba «0».',)

clabe = validate_clabe("012 180 00000000000 2")
print(clabe.details)
# {'banco': '012', 'banco_nombre': 'BBVA México', 'plaza': '180',
#  'cuenta': '00000000000', 'digito_control': '2'}

print(validate_curp("PEPR000229MJCRRRA8").details["fecha_nacimiento"])
# 2000-02-29

validate_uso_cfdi("D01", tipo_persona="moral").is_valid  # False
```

Cada función `validate_*` devuelve un `ValidationResult` con cuatro campos:

| Campo | Contenido |
| --- | --- |
| `is_valid` | `True` o `False`. |
| `normalized` | Valor sin espacios ni guiones, en mayúsculas. Se conserva aunque el valor sea inválido. |
| `errors` | Tupla con los mensajes de error en español. |
| `details` | Diccionario con los datos extraídos. Queda vacío si el valor es inválido. |

`resultado.to_dict()` devuelve un diccionario que se puede convertir a JSON. Cada validador tiene su equivalente booleano: `is_valid_rfc`, `is_valid_curp`, `is_valid_clabe`, `is_valid_nss`, `is_valid_codigo_postal`, `is_valid_regimen_fiscal` e `is_valid_uso_cfdi`.

Pasa los valores como texto. Un entero ya perdió los ceros iniciales de un código postal o de una CLABE, así que los validadores devuelven un error si reciben otro tipo.

Los validadores de catálogos aceptan `tipo_persona="fisica"` o `"moral"`. `validate_uso_cfdi` también acepta `regimen_fiscal` para revisar que el uso corresponda al régimen del receptor. Si solo pasas la clave, revisan que exista en el catálogo.

```python
from mx_fiscal_validators import validate_regimen_fiscal

validate_regimen_fiscal("601", tipo_persona="moral")
validate_uso_cfdi("G03", tipo_persona="fisica", regimen_fiscal="626")
```

Existen algunos RFC antiguos asignados por el SAT cuyo dígito no coincide con el algoritmo. Para esos casos, `validate_rfc(valor, check_digit=False)` revisa todo lo demás. Por defecto el dígito sí se revisa.

## Uso desde la terminal

```bash
mx-validate rfc XAXX010101000
mx-validate clabe 012180000000000002
mx-validate curp PEPR000229MJCRRRA8 --json
mx-validate uso-cfdi G03 --tipo-persona fisica --regimen 626
```

```text
OK        XAXX010101000  RFC genérico de público en general
OK        012180000000000002  BBVA México (012), plaza 180
```

Para revisar varios registros, pasa varios valores, envía una línea por valor a la entrada estándar o usa un CSV de una sola columna:

```bash
mx-validate cp 06600 44100 99999
printf 'XAXX010101000\nXEXX010101000\n' | mx-validate rfc --json
mx-validate nss --csv nss.csv
mx-validate curp --csv curps.csv --skip-header
```

El CSV debe estar en UTF-8; se acepta BOM. Si la primera fila es el nombre del identificador (`rfc`, `curp`, `clabe`, etc.), se omite automáticamente. Con otro encabezado, usa `--skip-header`. Las líneas en blanco se ignoran.

| Comando | Dato |
| --- | --- |
| `rfc` | RFC. `--no-check-digit` omite el dígito verificador. |
| `curp` | CURP. |
| `clabe` | CLABE interbancaria. |
| `nss` | NSS del IMSS. |
| `cp` | Código postal. |
| `regimen` | Régimen fiscal. Acepta `--tipo-persona`. |
| `uso-cfdi` | Uso de CFDI. Acepta `--tipo-persona` y `--regimen`. |

Con un solo valor como argumento, `--json` imprime un objeto; en los demás casos imprime una lista, con el número de línea cuando la entrada viene de un archivo o de la entrada estándar.

El código de salida es `0` si todos los valores son válidos y `1` si alguno es inválido o si hubo un error en la entrada. También puedes ejecutarlo con `python -m mx_fiscal_validators`.

## Qué valida cada función

| Función | Revisa | No revisa |
| --- | --- | --- |
| `validate_rfc` | 13 caracteres para persona física o 12 para persona moral, incluidas Ñ y &; fecha de calendario; dígito verificador del SAT; palabras inconvenientes en personas físicas. Acepta los RFC genéricos `XAXX010101000` y `XEXX010101000` sin exigirles el dígito. | No consulta el padrón del SAT ni el estatus del contribuyente. El RFC no indica el siglo de la fecha. No acepta RFC sin homoclave. |
| `validate_curp` | 18 caracteres según el patrón del SAT; fecha de nacimiento y siglo; sexo H, M o X; entidad federativa o NE; dígito verificador. | No consulta a RENAPO ni comprueba que la clave corresponda al nombre de una persona. Rechaza la Ñ, que RENAPO sustituye por X. |
| `validate_clabe` | 18 dígitos y dígito de control con pesos 3-7-1. Devuelve banco, plaza y cuenta. | No sabe si la cuenta existe. Solo incluye el nombre de los bancos principales; si el código no está en esa lista, `banco_nombre` es `None` y la CLABE puede seguir siendo válida. |
| `validate_nss` | 11 dígitos y dígito de Luhn. | No consulta al IMSS ni interpreta si la subdelegación o los años existen. |
| `validate_codigo_postal` | Cinco dígitos, de 01000 a 99999. | No consulta el catálogo de SEPOMEX, por lo que acepta códigos con formato correcto que no estén asignados. |
| `validate_regimen_fiscal` | Clave de `c_RegimenFiscal` de CFDI 4.0 y, opcionalmente, compatibilidad con persona física o moral. | Es una copia local del catálogo de diciembre de 2026. |
| `validate_uso_cfdi` | Clave de `c_UsoCFDI` de CFDI 4.0 y, opcionalmente, compatibilidad con el tipo de persona y el régimen fiscal. | No revisa el tipo de comprobante ni otras reglas del CFDI. El SAT puede actualizar los catálogos. |

## Arquitectura

```text
src/mx_fiscal_validators/
├── __init__.py     API pública
├── models.py       ValidationResult
├── validators.py   Normalización, dígitos de control y reglas de cada identificador
├── catalogs.py     Catálogos CFDI 4.0
├── cli.py          Comando mx-validate
└── py.typed        Marca de paquete tipado
tests/
```

La librería y el CLI usan las mismas funciones. Los validadores no leen archivos ni hacen peticiones de red.

## Cómo contribuir

```bash
git clone https://github.com/canaya2002/mx-fiscal-validators.git
cd mx-fiscal-validators
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy
pytest --cov
```

Si encuentras un valor que se valida mal, abre un [issue](https://github.com/canaya2002/mx-fiscal-validators/issues) o envía un pull request con una prueba. Usa datos ficticios o genéricos; no incluyas identificadores de personas reales.

## Proyectos relacionados

- [cfdi-mx](https://github.com/canaya2002/cfdi-mx): lee, valida y exporta XML de CFDI 4.0 y 3.3.
- [cfdi-to-excel](https://github.com/canaya2002/cfdi-to-excel): convierte lotes de CFDI a Excel o CSV.

## Licencia

[MIT](https://github.com/canaya2002/mx-fiscal-validators/blob/main/LICENSE) © 2026 Carlos Anaya Ruiz.

## Autor

Carlos Anaya Ruiz — fundador de la consultora de software, automatización e IA en Ciudad de México (desde mayo 2024; 40 proyectos, 25 empresas, USD 150K, más de 25,000 seguidores en redes)

- Sitio: [https://www.carlosanayaruiz.com](https://www.carlosanayaruiz.com)
- Enlaces: [https://www.carlosanayaruiz.com/es/enlaces?src=gh](https://www.carlosanayaruiz.com/es/enlaces?src=gh)
- Consultora: [https://www.carlosanayaruiz.com/es/consultora-de-software-mexico](https://www.carlosanayaruiz.com/es/consultora-de-software-mexico)

---

## English

Dependency-free Python library and CLI (Python 3.9+) for offline validation of Mexican RFC, CURP, CLABE, IMSS social security numbers, postal codes, and CFDI 4.0 tax regime and usage codes. Error messages are in Spanish. It checks structure and check digits only; it does not query the SAT or any other registry.

```bash
pip install mx-fiscal-validators
mx-validate rfc XAXX010101000 --json
```


---

## Soporte e implementación empresarial

¿Necesitas integrar esta utilidad con tu ERP, flujos de facturación, tableros ejecutivos o automatizaciones internas?

En **Carlos Anaya Ruiz · Consultoría de Software** diseñamos e implementamos integraciones a la medida, portales B2B y automatizaciones en Python e inteligencia artificial para empresas en México y Norteamérica.

- Sitio oficial: [carlosanayaruiz.com](https://www.carlosanayaruiz.com)
- Diagnóstico de automatización: [carlosanayaruiz.com/es/diagnostico](https://www.carlosanayaruiz.com/es/diagnostico)
- Programa de aliados técnicos: [carlosanayaruiz.com/es/aliados](https://www.carlosanayaruiz.com/es/aliados)
