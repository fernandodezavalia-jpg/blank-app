"""Motor de cálculo del costo financiero por descuento de cheques.

Todas las funciones de este módulo son puras: no tocan la base de datos ni la UI.
Los porcentajes se expresan siempre en unidades de "por ciento" (21.0 = 21 %).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date

# --- Constantes de plaza (Argentina) -----------------------------------------

BASE_DIAS_DEFAULT = 365
"""Base de días del año. Las financieras suelen usar 365; algunos bancos 360."""

IVA_GENERAL = 21.0
"""IVA que grava los intereses y las comisiones de la operación."""

IMPUESTO_CHEQUE_FINANCIERA = 2.5
"""Impuesto a los débitos y créditos cuando el cheque se negocia fuera del
circuito de cuenta corriente (financiera / cobro por ventanilla): 2,5 %."""

IDC_BANCARIO = 1.2
"""Impuesto al débito y al crédito bancario: 0,6 % + 0,6 % = 1,2 %."""

METODOS = ("directo", "racional")
BASES_IMPUESTO = ("nominal", "neto")

ESTADOS = ("en_cartera", "descontado", "cobrado", "rechazado")
TIPOS_CHEQUE = ("diferido", "comun", "echeq")


# --- Parámetros y resultado ---------------------------------------------------


@dataclass(frozen=True)
class ParametrosDescuento:
    """Condiciones pactadas con la financiera para descontar un cheque."""

    tna: float
    """Tasa nominal anual de descuento, en %."""

    metodo: str = "directo"
    """`directo`: el interés se calcula sobre el valor nominal (lo habitual en
    financieras). `racional`: se calcula sobre el valor efectivamente entregado."""

    base_dias: int = BASE_DIAS_DEFAULT
    iva_interes_pct: float = IVA_GENERAL
    comision_pct: float = 0.0
    iva_comision_pct: float = IVA_GENERAL
    gastos_fijos: float = 0.0
    """Gastos administrativos por cheque, en pesos (sellado manual, gestión, etc.)."""

    sellos_pct: float = 0.0
    """Impuesto de sellos, variable según jurisdicción."""

    impuesto_cheque_pct: float = IMPUESTO_CHEQUE_FINANCIERA
    base_impuesto_cheque: str = "nominal"
    dias_gracia: int = 0
    """Días que la financiera suma al plazo (clearing, "días banco")."""

    def validar(self) -> None:
        if self.metodo not in METODOS:
            raise ValueError(f"metodo debe ser uno de {METODOS}, no {self.metodo!r}")
        if self.base_impuesto_cheque not in BASES_IMPUESTO:
            raise ValueError(
                f"base_impuesto_cheque debe ser uno de {BASES_IMPUESTO}, "
                f"no {self.base_impuesto_cheque!r}"
            )
        if self.base_dias <= 0:
            raise ValueError("base_dias debe ser mayor a cero")


@dataclass(frozen=True)
class ResultadoDescuento:
    """Desagregado completo del costo de descontar un cheque."""

    dias: int
    dias_efectivos: int
    valor_nominal: float
    interes: float
    iva_interes: float
    comision: float
    iva_comision: float
    sellos: float
    impuesto_cheque: float
    gastos_fijos: float
    costo_total: float
    neto_acreditado: float
    costo_pct_nominal: float
    tna_efectiva: float
    tem_efectiva: float
    tea_efectiva: float

    def como_dict(self) -> dict:
        return asdict(self)

    @property
    def detalle_costos(self) -> list[tuple[str, float]]:
        """Los componentes del costo, en orden de aparición en la liquidación."""
        return [
            ("Interés (descuento)", self.interes),
            ("IVA sobre interés", self.iva_interes),
            ("Comisión", self.comision),
            ("IVA sobre comisión", self.iva_comision),
            ("Impuesto al cheque", self.impuesto_cheque),
            ("Impuesto de sellos", self.sellos),
            ("Gastos administrativos", self.gastos_fijos),
        ]


# --- Cálculo ------------------------------------------------------------------


def dias_entre(desde: date, hasta: date) -> int:
    """Días corridos entre dos fechas. Puede ser negativo si `hasta` ya pasó."""
    return (hasta - desde).days


def calcular_descuento(
    valor_nominal: float,
    fecha_descuento: date,
    fecha_vencimiento: date,
    parametros: ParametrosDescuento,
) -> ResultadoDescuento:
    """Liquida un cheque descontado y devuelve el costo financiero resultante.

    El plazo se cuenta en días corridos entre la fecha en que se descuenta el
    cheque y su fecha de vencimiento, más los días de gracia que cobre la
    financiera.
    """
    parametros.validar()

    if valor_nominal <= 0:
        raise ValueError("El valor nominal del cheque debe ser mayor a cero")

    dias = dias_entre(fecha_descuento, fecha_vencimiento)
    dias_efectivos = dias + parametros.dias_gracia
    if dias_efectivos <= 0:
        raise ValueError(
            "El plazo del descuento debe ser de al menos un día: el vencimiento "
            f"({fecha_vencimiento}) no puede ser anterior o igual a la fecha de "
            f"descuento ({fecha_descuento})."
        )

    factor = parametros.tna / 100 * dias_efectivos / parametros.base_dias

    if parametros.metodo == "directo":
        interes = valor_nominal * factor
    else:  # racional: el interés se calcula sobre el capital realmente entregado
        interes = valor_nominal - valor_nominal / (1 + factor)

    iva_interes = interes * parametros.iva_interes_pct / 100
    comision = valor_nominal * parametros.comision_pct / 100
    iva_comision = comision * parametros.iva_comision_pct / 100
    sellos = valor_nominal * parametros.sellos_pct / 100
    gastos_fijos = parametros.gastos_fijos

    if parametros.base_impuesto_cheque == "nominal":
        base_impuesto = valor_nominal
    else:
        base_impuesto = (
            valor_nominal - interes - iva_interes - comision - iva_comision - sellos - gastos_fijos
        )
    impuesto_cheque = max(base_impuesto, 0.0) * parametros.impuesto_cheque_pct / 100

    costo_total = (
        interes + iva_interes + comision + iva_comision + sellos + impuesto_cheque + gastos_fijos
    )
    neto_acreditado = valor_nominal - costo_total

    if neto_acreditado <= 0:
        raise ValueError(
            "Los costos superan el valor del cheque: revisá la tasa, el plazo y "
            "los gastos cargados."
        )

    return ResultadoDescuento(
        dias=dias,
        dias_efectivos=dias_efectivos,
        valor_nominal=valor_nominal,
        interes=interes,
        iva_interes=iva_interes,
        comision=comision,
        iva_comision=iva_comision,
        sellos=sellos,
        impuesto_cheque=impuesto_cheque,
        gastos_fijos=gastos_fijos,
        costo_total=costo_total,
        neto_acreditado=neto_acreditado,
        costo_pct_nominal=costo_total / valor_nominal * 100,
        **_tasas(valor_nominal, neto_acreditado, dias_efectivos, parametros.base_dias),
    )


def _tasas(
    valor_nominal: float, neto: float, dias: int, base_dias: int
) -> dict[str, float]:
    """Tasas de costo financiero total, medidas sobre la plata que realmente recibís."""
    costo = valor_nominal - neto
    relacion = valor_nominal / neto
    return {
        "tna_efectiva": costo / neto * (base_dias / dias) * 100,
        "tem_efectiva": (relacion ** (30 / dias) - 1) * 100,
        "tea_efectiva": (relacion ** (base_dias / dias) - 1) * 100,
    }


# --- Agregación de una operación con varios cheques ---------------------------


@dataclass
class ResumenOperacion:
    """Totales de un lote de cheques descontados en una misma operación."""

    cantidad: int = 0
    valor_nominal: float = 0.0
    costo_total: float = 0.0
    neto_acreditado: float = 0.0
    interes: float = 0.0
    iva_interes: float = 0.0
    comision: float = 0.0
    iva_comision: float = 0.0
    sellos: float = 0.0
    impuesto_cheque: float = 0.0
    gastos_fijos: float = 0.0
    plazo_promedio: float = 0.0
    costo_pct_nominal: float = 0.0
    tna_efectiva: float = 0.0
    tem_efectiva: float = 0.0
    tea_efectiva: float = 0.0
    base_dias: int = BASE_DIAS_DEFAULT
    resultados: list[ResultadoDescuento] = field(default_factory=list)


def resumir(
    resultados: list[ResultadoDescuento], base_dias: int = BASE_DIAS_DEFAULT
) -> ResumenOperacion:
    """Consolida varios cheques en un único costo financiero de la operación.

    El plazo promedio se pondera por el neto acreditado de cada cheque, que es
    el capital que efectivamente estás tomando prestado en cada tramo.
    """
    resumen = ResumenOperacion(base_dias=base_dias, resultados=list(resultados))
    if not resultados:
        return resumen

    resumen.cantidad = len(resultados)
    for r in resultados:
        resumen.valor_nominal += r.valor_nominal
        resumen.costo_total += r.costo_total
        resumen.neto_acreditado += r.neto_acreditado
        resumen.interes += r.interes
        resumen.iva_interes += r.iva_interes
        resumen.comision += r.comision
        resumen.iva_comision += r.iva_comision
        resumen.sellos += r.sellos
        resumen.impuesto_cheque += r.impuesto_cheque
        resumen.gastos_fijos += r.gastos_fijos

    resumen.plazo_promedio = (
        sum(r.neto_acreditado * r.dias_efectivos for r in resultados) / resumen.neto_acreditado
    )
    resumen.costo_pct_nominal = resumen.costo_total / resumen.valor_nominal * 100
    resumen_tasas = _tasas(
        resumen.valor_nominal, resumen.neto_acreditado, resumen.plazo_promedio, base_dias
    )
    resumen.tna_efectiva = resumen_tasas["tna_efectiva"]
    resumen.tem_efectiva = resumen_tasas["tem_efectiva"]
    resumen.tea_efectiva = resumen_tasas["tea_efectiva"]
    return resumen


# --- Utilidades para la agenda ------------------------------------------------


def estado_vencimiento(fecha_vencimiento: date, hoy: date, dias_alerta: int = 7) -> str:
    """Semáforo de la agenda: `vencido`, `por_vencer` o `en_plazo`."""
    faltan = dias_entre(hoy, fecha_vencimiento)
    if faltan < 0:
        return "vencido"
    if faltan <= dias_alerta:
        return "por_vencer"
    return "en_plazo"


def tasa_implicita(
    valor_nominal: float, neto_acreditado: float, dias: int, base_dias: int = BASE_DIAS_DEFAULT
) -> dict[str, float]:
    """Deduce el costo financiero a partir de lo que te liquidó la financiera.

    Útil cuando tenés el papel de la liquidación pero no el detalle de cómo la
    armaron: con el valor nominal, el neto acreditado y el plazo alcanza.
    """
    if neto_acreditado <= 0:
        raise ValueError("El neto acreditado debe ser mayor a cero")
    if dias <= 0:
        raise ValueError("El plazo debe ser de al menos un día")
    tasas = _tasas(valor_nominal, neto_acreditado, dias, base_dias)
    tasas["costo_total"] = valor_nominal - neto_acreditado
    tasas["costo_pct_nominal"] = (valor_nominal - neto_acreditado) / valor_nominal * 100
    return tasas
