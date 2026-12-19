import pytest

from app.cost_model import MaterialInput, Part, calculate


def test_should_cost_breakdown():
    part = Part(
        name="Test part",
        materials=[MaterialInput(material="aluminium", net_kg=2.0, scrap_rate=0.25)],
        machine_hours=0.1, machine_rate_usd=100,
        labour_hours=0.2, labour_rate_usd=50,
        overhead_rate=0.1, profit_margin=0.05,
    )
    result = calculate(part, {"aluminium": 2.0})

    assert result.material_lines[0].gross_kg == pytest.approx(2.5)
    assert result.material_cost == pytest.approx(5.0)   # 2.5 kg * $2
    assert result.process_cost == pytest.approx(20.0)   # 0.1*100 + 0.2*50
    assert result.overhead == pytest.approx(2.5)        # 25 * 10%
    assert result.profit == pytest.approx(1.38)         # 27.5 * 5%, rounded
    assert result.total == pytest.approx(28.88)


def test_unknown_material_raises():
    part = Part(name="x", materials=[MaterialInput(material="gold", net_kg=1)])
    with pytest.raises(KeyError):
        calculate(part, {"aluminium": 2.0})
