from src.configuration.basic_asset import BasicAsset
from src.configuration.solar_pv import solarpv
import numpy as np
import json
import datetime


class SolarPVProduction(BasicAsset):

    def __init__(self):
        """
        Initialisation of the energy source by number of solar panels and maximum production
        """
        with open("assets_positions.json", "r") as file:
            self.assets_data = json.load(file)
        self.__panel_quantity = self.assets_data["wind"]["number"]

        with open("config.json", "r") as file:
            config_data = json.load(file)
        self.__panel_quantity = config_data["app_config"]["solar_pv"]["panel_quantity"]

    def get_production(self, begin_date, end_date, interval):
        # Initialize an empty list to store all production profiles
        all_profiles = []
        self.__init__()
        # Initialize an empty list to store all production profiles
        panels_data = self.assets_data["solar_pv"]["positions"]

        for panel in panels_data:
            if "parameters" not in panel:
                continue  # Skip if no parameters are defined

            panel_params = panel["parameters"]

            # Initialize the panel object with this parameters
            spv = solarpv.solarPV(
                maxProduction=panel_params["maxProduction"],
                orientation=panel_params["orientation"],
                inclination=panel_params["inclination"],
            )
            print(spv.maxProduction)

            profile = spv.getProdAttenuationSUNPosition(begin_date, end_date, interval)
            all_profiles.append(list(profile))

        if not all_profiles:
            # Return zero production if no valid panels found
            hours = int((end_date - begin_date).total_seconds() / 3600) + 1
            return [0] * hours
        # Sum all production profiles
        result_production = list(np.sum(all_profiles, axis=0))
        return result_production

    def get_quantity(self):
        return self.__panel_quantity

    def set_quantity(self, new_quantity):
        self.__panel_quantity = new_quantity

    def change_date(self, new_date):
        begin = datetime.datetime.combine(new_date, datetime.time(0, 0, 0))
        end = datetime.datetime.combine(new_date, datetime.time(23, 59, 59))
        with open("config.json", "r") as file:
            config_data = json.load(file)
        try:
            t = list(self.get_production(begin, end, datetime.timedelta(minutes=60)))
            print(t)
            config_data["model_config"]["generators"][0]["p_set"] = t
        except:
            if end.month > 10 or end.month < 5:
                config_data["model_config"]["generators"][0]["p_set"] = [
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0.21348315,
                    0.56741573,
                    0.85393258,
                    0.96797753,
                    1.10492404,
                    1.24606742,
                    1.29357866,
                    1.25509687,
                    1.35730337,
                    1.02808989,
                    0.64044944,
                    0.04494382,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                ]
            else:
                config_data["model_config"]["generators"][0]["p_set"] = [
                    0,
                    0,
                    0,
                    0,
                    0.52688172,
                    1.14193548,
                    1.47219869,
                    1.68765788,
                    1.77656634,
                    1.77051956,
                    1.67447769,
                    1.60595434,
                    1.59701015,
                    1.70967742,
                    1.69608459,
                    1.73077836,
                    1.8869654,
                    1.59457647,
                    1.14516129,
                    0.27419355,
                    0,
                    0,
                    0,
                    0,
                ]

        with open("config.json", "w") as file:
            json.dump(config_data, file)
        # return t

    def add_assets(self, n=1):
        # A implémenter
        pass

    def remove_assets(self, n=1):
        # A implémenter
        pass
