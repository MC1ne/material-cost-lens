"""Should-cost calculation for a part.

A simplified version of how cost engineers build up a part price bottom-up:

    material cost  = sum(net weight * (1 + scrap rate) * price per kg)
    process cost   = machine hours * machine rate + labour hours * labour rate
    manufacturing  = material + process
    overhead       = manufacturing * overhead rate      (SG&A, logistics, ...)
    profit         = (manufacturing + overhead) * profit margin
    should-cost    = manufacturing + overhead + profit
"""

from pydantic import BaseModel, Field


class MaterialInput(BaseModel):
    material: str = Field(description="Key from config.MATERIALS, e.g. 'aluminium'")
    net_kg: float = Field(gt=0, description="Weight of the material in the finished part")
    scrap_rate: float = Field(default=0.1, ge=0, lt=1, description="Share of extra material lost in production")


class Part(BaseModel):
    name: str
    materials: list[MaterialInput]
    machine_hours: float = Field(default=0, ge=0)
    machine_rate_usd: float = Field(default=60, ge=0, description="USD per machine hour")
    labour_hours: float = Field(default=0, ge=0)
    labour_rate_usd: float = Field(default=45, ge=0, description="USD per labour hour")
    overhead_rate: float = Field(default=0.12, ge=0)
    profit_margin: float = Field(default=0.06, ge=0)


class MaterialLine(BaseModel):
    material: str
    gross_kg: float
    usd_per_kg: float
    cost: float


class CostBreakdown(BaseModel):
    part: str
    material_lines: list[MaterialLine]
    material_cost: float
    process_cost: float
    overhead: float
    profit: float
    total: float


def calculate(part: Part, prices: dict[str, float]) -> CostBreakdown:
    """prices: {material_key: usd_per_kg}. Raises KeyError for an unknown material."""
    lines = []
    for item in part.materials:
        if item.material not in prices:
            raise KeyError(f"No price for material '{item.material}'")
        gross_kg = item.net_kg * (1 + item.scrap_rate)
        price = prices[item.material]
        lines.append(MaterialLine(material=item.material, gross_kg=gross_kg, usd_per_kg=price, cost=gross_kg * price))

    material_cost = sum(line.cost for line in lines)
    process_cost = part.machine_hours * part.machine_rate_usd + part.labour_hours * part.labour_rate_usd
    manufacturing = material_cost + process_cost
    overhead = manufacturing * part.overhead_rate
    profit = (manufacturing + overhead) * part.profit_margin

    return CostBreakdown(
        part=part.name,
        material_lines=lines,
        material_cost=round(material_cost, 2),
        process_cost=round(process_cost, 2),
        overhead=round(overhead, 2),
        profit=round(profit, 2),
        total=round(manufacturing + overhead + profit, 2),
    )
