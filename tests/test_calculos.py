from datetime import date

import pytest

from cheques.calculos import (
    IMPUESTO_CHEQUE_FINANCIERA,
    ParametrosDescuento,
    calcular_descuento,
    estado_vencimiento,
    resumir,
    tasa_implicita,
)


def test_descuento_directo_sin_gastos():
    """Un cheque de $1.000.000 a 90 días al 60 % TNA, solo interés e IVA."""
    r = calcular_descuento(
        1_000_000,
        date(2026, 1, 1),
        date(2026, 4, 1),
        ParametrosDescuento(tna=60, impuesto_cheque_pct=0),
    )
    assert r.dias == 90
    assert r.interes == pytest.approx(1_000_000 * 0.60 * 90 / 365)
    assert r.iva_interes == pytest.approx(r.interes * 0.21)
    assert r.impuesto_cheque == 0
    assert r.neto_acreditado == pytest.approx(1_000_000 - r.interes - r.iva_interes)


def test_impuesto_al_cheque_sobre_nominal():
    r = calcular_descuento(
        1_000_000,
        date(2026, 1, 1),
        date(2026, 3, 2),
        ParametrosDescuento(tna=50),
    )
    assert r.impuesto_cheque == pytest.approx(1_000_000 * IMPUESTO_CHEQUE_FINANCIERA / 100)
    assert r.impuesto_cheque == pytest.approx(25_000)


def test_impuesto_al_cheque_sobre_neto_es_menor():
    comunes = dict(tna=60)
    sobre_nominal = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 4, 1),
        ParametrosDescuento(base_impuesto_cheque="nominal", **comunes),
    )
    sobre_neto = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 4, 1),
        ParametrosDescuento(base_impuesto_cheque="neto", **comunes),
    )
    assert sobre_neto.impuesto_cheque < sobre_nominal.impuesto_cheque
    assert sobre_neto.neto_acreditado > sobre_nominal.neto_acreditado


def test_metodo_racional_cobra_menos_interes_que_el_directo():
    comunes = dict(tna=80, impuesto_cheque_pct=0)
    directo = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 7, 1),
        ParametrosDescuento(metodo="directo", **comunes),
    )
    racional = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 7, 1),
        ParametrosDescuento(metodo="racional", **comunes),
    )
    assert racional.interes < directo.interes


def test_todos_los_conceptos_suman_el_costo_total():
    r = calcular_descuento(
        2_500_000,
        date(2026, 3, 10),
        date(2026, 6, 10),
        ParametrosDescuento(
            tna=72, comision_pct=1.5, gastos_fijos=8_000, sellos_pct=1.2, dias_gracia=3
        ),
    )
    assert r.dias == 92
    assert r.dias_efectivos == 95
    assert sum(monto for _, monto in r.detalle_costos) == pytest.approx(r.costo_total)
    assert r.valor_nominal - r.costo_total == pytest.approx(r.neto_acreditado)


def test_la_tna_efectiva_supera_a_la_tna_pactada():
    """El impuesto, el IVA y los gastos hacen que el costo real sea mayor."""
    r = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 4, 1), ParametrosDescuento(tna=60)
    )
    assert r.tna_efectiva > 60
    assert r.tea_efectiva > r.tna_efectiva


def test_base_360_encarece_respecto_de_365():
    a365 = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 4, 1),
        ParametrosDescuento(tna=60, base_dias=365),
    )
    a360 = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 4, 1),
        ParametrosDescuento(tna=60, base_dias=360),
    )
    assert a360.interes > a365.interes


def test_vencimiento_anterior_al_descuento_es_error():
    with pytest.raises(ValueError, match="al menos un día"):
        calcular_descuento(
            100_000, date(2026, 5, 1), date(2026, 4, 1), ParametrosDescuento(tna=60)
        )


def test_costos_que_superan_el_nominal_son_error():
    with pytest.raises(ValueError, match="superan el valor del cheque"):
        calcular_descuento(
            100_000, date(2026, 1, 1), date(2027, 6, 1), ParametrosDescuento(tna=300)
        )


def test_importe_no_positivo_es_error():
    with pytest.raises(ValueError, match="mayor a cero"):
        calcular_descuento(0, date(2026, 1, 1), date(2026, 4, 1), ParametrosDescuento(tna=60))


def test_metodo_invalido_es_error():
    with pytest.raises(ValueError, match="metodo debe ser"):
        calcular_descuento(
            100_000, date(2026, 1, 1), date(2026, 4, 1),
            ParametrosDescuento(tna=60, metodo="compuesto"),
        )


def test_resumen_de_un_lote_suma_y_pondera():
    p = ParametrosDescuento(tna=65)
    cheques = [
        calcular_descuento(1_000_000, date(2026, 1, 1), date(2026, 3, 1), p),
        calcular_descuento(500_000, date(2026, 1, 1), date(2026, 5, 1), p),
    ]
    total = resumir(cheques)

    assert total.cantidad == 2
    assert total.valor_nominal == pytest.approx(1_500_000)
    assert total.costo_total == pytest.approx(sum(c.costo_total for c in cheques))
    assert total.neto_acreditado == pytest.approx(sum(c.neto_acreditado for c in cheques))
    # El plazo ponderado cae entre los dos plazos individuales.
    assert cheques[0].dias_efectivos < total.plazo_promedio < cheques[1].dias_efectivos


def test_resumen_vacio_no_rompe():
    total = resumir([])
    assert total.cantidad == 0
    assert total.costo_total == 0


def test_tasa_implicita_reconstruye_el_costo_de_una_liquidacion():
    r = calcular_descuento(
        1_000_000, date(2026, 1, 1), date(2026, 4, 1), ParametrosDescuento(tna=60)
    )
    implicita = tasa_implicita(r.valor_nominal, r.neto_acreditado, r.dias_efectivos)
    assert implicita["tna_efectiva"] == pytest.approx(r.tna_efectiva)
    assert implicita["tea_efectiva"] == pytest.approx(r.tea_efectiva)
    assert implicita["costo_total"] == pytest.approx(r.costo_total)


@pytest.mark.parametrize(
    "vencimiento, esperado",
    [
        (date(2026, 5, 1), "vencido"),
        (date(2026, 6, 3), "por_vencer"),
        (date(2026, 8, 1), "en_plazo"),
    ],
)
def test_semaforo_de_la_agenda(vencimiento, esperado):
    assert estado_vencimiento(vencimiento, date(2026, 6, 1)) == esperado
