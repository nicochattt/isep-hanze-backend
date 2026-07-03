import pandas as pd
from src.entity.Wind_Turbines_Entity import WindTurbineEntity
from src.network.elements.Carrier import CarrierType
from src.network.elements.generators import Generators


class WindTurbine(Generators):
    def __init__(self, name, bus, data: WindTurbineEntity):
        self.data = data
        super().__init__(
            name=name,
            bus=bus,
            p_nom=data.p_nom,
            efficiency=data.efficiency,
            carrier=CarrierType.EOLIEN,
            capital_cost=data.capital_cost,
            marginal_cost=data.marginal_cost,
            stand_by_cost=data.stand_by_cost,
            build_year=data.build_year,
            lifetime=data.lifetime
        )

    def get_element_type(self) -> str:
        return "Generator"

    def get_profile(self, snapshots: pd.DatetimeIndex) -> pd.Series | None:
        raw_profile = self.data.get_profile(snapshots)
        if raw_profile is not None:
            return self.efficiency * raw_profile
        return None
