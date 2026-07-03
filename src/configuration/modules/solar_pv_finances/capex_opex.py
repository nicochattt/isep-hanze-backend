import pypsa
import pandas as pd
import json

with open('config.json', 'r') as file:
    config_data = json.load(file)


# compute solar panel capex#
def solar_capex(solar_pv_price, solar_pv_installation_price):
    """
    The calculation of capital expenditure for solar panel system installation
    :param solar_pv_price:
    :param solar_pv_installation_price:
    :return:
    """
    capex = solar_pv_installation_price + solar_pv_price * config_data['app_config']['solar_pv']['panel_quantity']
    return capex

# compute solar panel opex#


def solar_opex(cleaning_solar_panel_price, solar_pv_maintenance_price):
    """
    The calculation of operational expenditure for solar panel system
    :param cleaning_solar_panel_price:
    :param solar_pv_maintenance_price:
    :return:
    """

    opex = solar_pv_maintenance_price + cleaning_solar_panel_price
    return opex



