from src.network.elements import Elements
from src.network.elements.Carrier import CarrierType
from abc import ABC


class Generators(ABC,Elements):

    def __init__(self, p_nom, efficiency, carrier: CarrierType, capital_cost, marginal_cost, stand_by_cost, build_year,lifetime ):
        self.p_nom = p_nom
        self.efficiency = efficiency
        self.carrier = carrier.value
        self.capital_cost = capital_cost
        self.marginal_cost = marginal_cost
        self.stand_by_cost = stand_by_cost
        self.build_year = build_year
        self.lifetime = lifetime