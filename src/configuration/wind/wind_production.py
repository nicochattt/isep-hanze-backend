# from configuration.basic_asset import BasicAsset
#
# class WindProduction(BasicAsset):
#     def change_date(self, new_date):
#         # A implémenter
#         pass
#
#     def add_assets(self, n=1):
#         # A implémenter
#         pass
#
#     def remove_assets(self, n=1):
#         # A implémenter
#         pass
#
# from src.configuration.basic_asset import BasicAsset
# from src.configuration.wind import wind_turbines
# import json
# import datetime
#
# class WindProduction(BasicAsset):
#
#     def __init__(self):
#         """
#         Initialisation of the energy source by number of solar panels and maximum production
#         """
#
#         with open('config.json', 'r') as file:
#             config_data = json.load(file)
#         self.turbines_quantity = config_data['app_config']['wind_turbines']['turbines_quantity']
#
#     def get_production(self, begin_date, end_date, interval):
#         with open('assets_positions.json', 'r') as file:
#             params = json.load(file)
#
#         # Extract wind parameters
#         wind_params = params["wind"]
#
#         # Initialize the WT object
#         wt = wind_turbines.WT(
#             max_production=wind_params["max_production"],
#             cut_in_speed=wind_params["cut_in_speed"],
#             rated_speed=wind_params["rated_speed"],
#             cut_out_speed=wind_params["cut_out_speed"],
#             rotor_diameter=wind_params["rotor_diameter"],
#             capital_cost=wind_params["capital_cost"],
#             operational_life=wind_params["operational_life"],
#             opex_per_kwh=wind_params["opex_per_kwh"],
#             hub_height=wind_params["hub_height"],
#             measurement_height=wind_params["measurement_height"]
#         )
#
#
#         profile = wt.get_energy_profile(begin_date, end_date, datetime.timedelta(hours=1))
#
#         result_production = list(profile['production_profile']) * self.turbines_quantity
#         return result_production
#
    # def get_quantity(self):
    #     return self.turbines_quantity
    #
    # def set_quantity(self, new_quantity):
    #     self.turbines_quantity = new_quantity
    #
    # def change_date(self, new_date):
    #     # return
    #     begin = datetime.datetime.combine(new_date, datetime.time(0, 0, 0))
    #     end = datetime.datetime.combine(new_date, datetime.time(23, 59, 59))
    #     with open('config.json', 'r') as file:
    #         config_data = json.load(file)
    #     energy_profile = list()
    #     try:
    #         energy_profile = self.get_production(begin, end, datetime.timedelta(minutes=60))
    #
    #         config_data["model_config"]["generators"][1]["p_set"] = energy_profile
    #     except:
    #         config_data["model_config"]["generators"][1]["p_set"] = [0, 0, 0, 0, 0, 0, 0, 0,
    #                                                                  0, 0, 0, 0,
    #                                                                  0, 0, 0, 0,
    #                                                                  0, 0, 0, 0, 0, 0, 0, 0]
    #
    #
    #     with open('config.json', 'w') as file:
    #         json.dump(config_data, file)
    #
    # def add_assets(self, n=1):
    #     # A implémenter
    #     pass
    #
    # def remove_assets(self, n=1):
    #     # A implémenter
    #     pass
from src.configuration.basic_asset import BasicAsset
from src.configuration.wind import wind_turbines
import json
import datetime
import numpy as np


class WindProduction(BasicAsset):

    def __init__(self):
        """
        Initialization of the wind energy source
        """
        with open('assets_positions.json', 'r') as file:
            self.assets_data = json.load(file)
        self.turbines_quantity = self.assets_data["wind"]["number"]

    def get_production(self, begin_date, end_date, interval):
        # Initialize an empty list to store all production profiles
        all_profiles = []

        self.__init__()
        # Get wind parameters for each turbine
        wind_turbines_data = self.assets_data["wind"]["positions"]

        for turbine in wind_turbines_data:
            if "parameters" not in turbine:
                continue  # Skip if no parameters are defined

            params = turbine["parameters"]

            # Initialize the WT object with this turbine's parameters
            wt = wind_turbines.WT(
                max_production=params["max_production"],
                cut_in_speed=params["cut_in_speed"],
                rated_speed=params["rated_speed"],
                cut_out_speed=params["cut_out_speed"],
                rotor_diameter=params["rotor_diameter"],
                capital_cost=params["capital_cost"],
                operational_life=params["operational_life"],
                opex_per_kwh=params["opex_per_kwh"],
                hub_height=params["hub_height"],
                measurement_height=params["measurement_height"]
            )
            print('Max production', params["max_production"])

            # Get energy profile for this turbine
            profile = wt.get_energy_profile(begin_date, end_date, interval)
            all_profiles.append(list(profile['production_profile']))
        if not all_profiles:
            # Return zero production if no valid turbines found
            hours = int((end_date - begin_date).total_seconds() / 3600) + 1
            return [0] * hours
        # Sum all production profiles
        result_production = list(np.sum(all_profiles, axis=0))
        return result_production

    def get_quantity(self):
        return self.turbines_quantity

    def set_quantity(self, new_quantity):
        self.turbines_quantity = new_quantity

    def change_date(self, new_date):
        # return
        begin = datetime.datetime.combine(new_date, datetime.time(0, 0, 0))
        end = datetime.datetime.combine(new_date, datetime.time(23, 59, 59))
        with open('config.json', 'r') as file:
            config_data = json.load(file)
        energy_profile = list()
        try:
            energy_profile = self.get_production(begin, end, datetime.timedelta(minutes=60))

            config_data["model_config"]["generators"][1]["p_set"] = energy_profile
        except:
            config_data["model_config"]["generators"][1]["p_set"] = [0, 0, 0, 0, 0, 0, 0, 0,
                                                                     0, 0, 0, 0,
                                                                     0, 0, 0, 0,
                                                                     0, 0, 0, 0, 0, 0, 0, 0]
        print('energy profile wind test', energy_profile)

        with open('config.json', 'w') as file:
            json.dump(config_data, file)

        return energy_profile

    def add_assets(self, n=1):
        # A implémenter
        pass

    def remove_assets(self, n=1):
        # A implémenter
        pass
    #
    # def get_quantity(self):
    #     return self.turbines_quantity
    #
    # def set_quantity(self, new_quantity):
    #     self.turbines_quantity = new_quantity
    #     # Update the assets_positions.json if needed
    #     with open('assets_positions.json', 'r') as file:
    #         data = json.load(file)
    #     data["wind"]["number"] = new_quantity
    #     with open('assets_positions.json', 'w') as file:
    #         json.dump(data, file)
    #
    # def change_date(self, new_date):
    #     begin = datetime.datetime.combine(new_date, datetime.time(0, 0, 0))
    #     end = datetime.datetime.combine(new_date, datetime.time(23, 59, 59))
    #
    #     with open('config.json', 'r') as file:
    #         config_data = json.load(file)
    #
    #     try:
    #         energy_profile = self.get_production(begin, end, datetime.timedelta(hours=1))
    #         config_data["model_config"]["generators"][1]["p_set"] = energy_profile
    #     except Exception as e:
    #         print(f"Error calculating wind production: {e}")
    #         # Default to zero production if there's an error
    #         config_data["model_config"]["generators"][1]["p_set"] = [0] * 24
    #
    #     with open('config.json', 'w') as file:
    #         json.dump(config_data, file)
    #
    # def add_assets(self, n=1):
    #     with open('assets_positions.json', 'r') as file:
    #         data = json.load(file)
    #     data["wind"]["number"] += n
    #     self.turbines_quantity = data["wind"]["number"]
    #     with open('assets_positions.json', 'w') as file:
    #         json.dump(data, file)
    #
    # def remove_assets(self, n=1):
    #     with open('assets_positions.json', 'r') as file:
    #         data = json.load(file)
    #     data["wind"]["number"] = max(0, data["wind"]["number"] - n)
    #     self.turbines_quantity = data["wind"]["number"]
    #     with open('assets_positions.json', 'w') as file:
    #         json.dump(data, file)