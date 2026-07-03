from src.configuration.modules.weather_api.api import WeatherAPI
import datetime
import numpy as np
import math

class WT:
    def __init__(self, max_production: float= 10.0, cut_in_speed: float = 3.0,
                 rated_speed: float = 17.0, cut_out_speed: float = 25.0,
                 rotor_diameter: float = 82.0, capital_cost: float = 1500000,
                 operational_life: int = 20, opex_per_kwh: float = 0.02,
                 hub_height : int = 100, measurement_height: int =10,
                 alpha=0.2):
        """
        Initializes a Wind Turbine with technical and financial parameters.

        Args:
            max_production: Maximum power output in kW (rated power)
            cut_in_speed: Wind speed at which turbine starts producing power (m/s)
            rated_speed: Wind speed at which turbine reaches rated power (m/s)
            cut_out_speed: Wind speed at which turbine shuts down for safety (m/s)
            rotor_diameter: Diameter of turbine rotor in meters
            capital_cost: Total initial investment cost in USD
            operational_life: Expected lifespan in years
            opex_per_kwh: Operational cost per kWh produced in USD
        """
        self.max_production = max_production
        self.cut_in_speed = cut_in_speed
        self.rated_speed = rated_speed
        self.cut_out_speed = cut_out_speed
        self.rotor_diameter = rotor_diameter
        self.capital_cost = capital_cost
        self.operational_life = operational_life
        self.opex_per_kwh = opex_per_kwh
        self.hub_height = hub_height
        self.measurement_height = measurement_height
        self.alpha = alpha
        self.weather_api = WeatherAPI()


        # Calculate swept area for power calculations
        self.swept_area = math.pi * (self.rotor_diameter / 2) ** 2

    def adjust_wind_speed(self, wind_speeds):
        """
        Adjust wind speeds from measurement height to hub height

        Args:
            wind_speeds: Array of wind speeds at measurement height

        Returns:
            Array of wind speeds adjusted to hub height
        """
        adjustment_factor = (self.hub_height / self.measurement_height) ** self.alpha
        return wind_speeds * adjustment_factor

    def _power_curve(self, wind_speed: float) -> float:
        """
        Calculate power output based on wind speed using a simplified power curve.

        Args:
            wind_speed: Current wind speed in m/s

        Returns:
            Power output in kW (0 to max_production)
        """
        if wind_speed < self.cut_in_speed or wind_speed > self.cut_out_speed:
            return 0.0
        elif wind_speed < self.rated_speed:
            # Cubic relationship between wind speed and power below rated speed
            return self.max_production * ((wind_speed - self.cut_in_speed) /
                                          (self.rated_speed - self.cut_in_speed)) ** 3
        else:
            return self.max_production

    def get_production(self, begin: datetime.datetime,
                       end: datetime.datetime,
                       interval: datetime.timedelta) -> np.ndarray:
        """
        Calculate energy production profile for given time period.

        Args:
            begin: Start datetime
            end: End datetime
            interval: Time interval for production values

        Returns:
            numpy array of energy production in kWh for each interval
        """
        # Get wind speed data for the period (measured at measurement_height)
        wind_speed_data = self.weather_api.getWindSpeed(begin, end, interval)

        # Adjust wind speeds to hub height
        wind_speed_hub = self.adjust_wind_speed(wind_speed_data)

        # Convert wind speeds to power output using power curve
        power_output_kw = np.array([self._power_curve(ws) for ws in wind_speed_hub])

        # Convert power to energy (kWh) by multiplying by time (hours)
        interval_hours = interval.total_seconds() / 3600
        production_kwh = power_output_kw * interval_hours

        return production_kwh
    # def get_production(self, begin: datetime.datetime,
    #                    end: datetime.datetime,
    #                    interval: datetime.timedelta) -> np.ndarray:
    #     """
    #     Calculate energy production profile for given time period.
    #
    #     Args:
    #         begin: Start datetime
    #         end: End datetime
    #         interval: Time interval for production values
    #
    #     Returns:
    #         numpy array of energy production in kWh for each interval
    #     """
    #
    #     # Get wind speed data for the period
    #     wind_speed_data = self.weather_api.getWindSpeed(begin, end, interval)
    #
    #
    #     # Convert wind speeds to power output using power curve
    #     power_output_kw = np.array([self._power_curve(ws) for ws in wind_speed_data])
    #
    #     # Convert power to energy (kWh) by multiplying by time (hours)
    #     interval_hours = interval.total_seconds() / 3600
    #     production_kwh = power_output_kw * interval_hours
    #
    #     return production_kwh

    def calculate_opex(self, production_kwh: np.ndarray) -> float:
        """
        Calculate operational expenses for given production profile.

        Args:
            production_kwh: Array of energy production in kWh

        Returns:
            Total OPEX in USD for the production period
        """
        return np.sum(production_kwh) * self.opex_per_kwh

    def calculate_capex(self) -> dict:
        """
        Calculate capital expenditure metrics.

        Returns:
            Dictionary with CAPEX breakdown and metrics
        """
        return {
            'total_capex': self.capital_cost,
            'annualized_capex': self.capital_cost / self.operational_life,
            'operational_life_years': self.operational_life
        }

    def calculate_lcoe(self, annual_production_kwh: float) -> float:
        """
        Calculate Levelized Cost of Energy (LCOE) in USD/kWh.

        Args:
            annual_production_kwh: Estimated annual energy production in kWh

        Returns:
            LCOE in USD per kWh
        """
        # Discount rate (could be parameterized)
        discount_rate = 0.05

        # Calculate present value of costs
        pv_capex = self.capital_cost
        pv_opex = sum([(self.opex_per_kwh * annual_production_kwh) /
                       ((1 + discount_rate) ** year)
                       for year in range(1, self.operational_life + 1)])

        # Calculate present value of energy production
        pv_energy = sum([annual_production_kwh /
                         ((1 + discount_rate) ** year)
                         for year in range(1, self.operational_life + 1)])

        return (pv_capex + pv_opex) / pv_energy

    def get_energy_profile(self, begin: datetime.datetime,
                           end: datetime.datetime,
                           interval: datetime.timedelta) -> dict:
        """
        Get complete energy profile with financial metrics for the period.

        Args:
            begin: Start datetime
            end: End datetime
            interval: Time interval for production values

        Returns:
            Dictionary containing production profile and financial metrics
        """
        production_kwh = self.get_production(begin, end, interval)
        total_production = np.sum(production_kwh)

        # Calculate period length in years for annualization
        period_length_years = (end - begin).total_seconds() / (365.25 * 24 * 3600)

        return {
            'production_profile': production_kwh,
            'total_production_kwh': total_production,
            'opex': self.calculate_opex(production_kwh),
            'annualized_opex': self.calculate_opex(production_kwh) / period_length_years,
            'capex': self.calculate_capex(),
            'capacity_factor': total_production / (self.max_production *
                                                   (end - begin).total_seconds() / 3600),
            'estimated_annual_production': total_production / period_length_years
        }