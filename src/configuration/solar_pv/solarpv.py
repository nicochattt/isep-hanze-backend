from src.configuration.modules.weather_api.api import WeatherAPI
import datetime
import numpy as np
import math


class solarPV:
    def __init__(self, maxProduction: float, orientation: float, inclination: float):
        """
        Initialisation of mandatory data for an solarPV
        """
        self.orientation = orientation
        self.inclination = inclination
        self.maxProduction = maxProduction
        self.weather_api = WeatherAPI()
        # self.solar_pv_production =  SolarPVProduction()

    def getProduction(
        self,
        begin: datetime.datetime,
        end: datetime.datetime,
        interval: datetime.timedelta,
    ):
        """
        Return the production of a solar pannel during time without any attenuation (the cloud parameter are implement directly in the data rturn by KNMI API)

        """

        irradiance_data = self.weather_api.getSunshinePercentage(begin, end, interval)
        production_kwh = (
            self.maxProduction * irradiance_data * interval.total_seconds() / (600 * 6)
        )
        return production_kwh

    def getProdAttenuationTemp(
        self,
        begin: datetime.datetime,
        end: datetime.datetime,
        interval: datetime.timedelta,
    ):
        """
        Return the production of solar pv with temperature effects
        """
        production_kwh = self.getProduction(begin, end, interval)
        wind_velocity = 0
        temparature_air = self.weather_api.getTemperatureCelcius(begin, end, interval)
        temperature_pv = temparature_air + production_kwh * math.exp(
            -3.3 - 0.08 * wind_velocity
        )
        production_att_temp = (1 - 0.005 * (temperature_pv - 25)) * production_kwh
        return production_att_temp

    def getProdAttenuationSUNPosition(
        self,
        begin: datetime.datetime,
        end: datetime.datetime,
        interval: datetime.timedelta,
    ):
        """
        Return the production of solar pv with sun position effect
        """
        altitude_deg, azimuth_deg = self.weather_api.getSolarMouvement(
            begin, end, interval
        )
        production_att_temp = self.getProdAttenuationTemp(begin, end, interval)
        ##degree to radians
        calc_radians = np.vectorize(math.radians)
        calc_sin = np.vectorize(math.sin)
        calc_cos = np.vectorize(math.cos)
        calc_max = np.vectorize(max)
        altitudeSUN = calc_radians(altitude_deg)
        azimuthSUN = calc_radians(azimuth_deg)
        inclinationPANEL = math.radians(self.inclination)
        orientationPANEL = math.radians(self.orientation)

        ##Caculation du cos(angle of incidence) --> angle between the sun's rays and the panel, efficiency when is perpendicular to sunshine = 0°
        cos_angle_incidence = calc_sin(altitudeSUN) * math.cos(
            inclinationPANEL
        ) + calc_cos(altitudeSUN) * math.sin(inclinationPANEL) * calc_cos(
            azimuthSUN - orientationPANEL
        )
        cos_angle_incidence = calc_max(
            cos_angle_incidence, np.zeros(np.size(cos_angle_incidence))
        )  # no light if full shadow
        production_sun = production_att_temp * cos_angle_incidence
        return production_sun
