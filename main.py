from fastapi.responses import HTMLResponse
import pypsa
import pandas as pd
import json
import datetime
import numpy as np
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

# import matplotlib.pyplot as plt
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI, HTTPException, Body, Request
from typing import Dict, Any, Optional

from src.network.Network_Manager import NetworkManager as nm

from src.configuration.solar_pv.solar_pv_production import SolarPVProduction
from src.configuration.wind.wind_production import WindProduction
from src.configuration.ev.ev_load import EvLoad
from src.configuration.households.households_load import HouseholdsLoad
from src.configuration.hydrogen.hydrogen_battery import HydrogenBattery
from src.configuration.neighborhood.neighborhood_battery import NeighborhoodBattery

solar_prod = SolarPVProduction()
wind_prod = WindProduction()
ev_load = EvLoad()
households_load = HouseholdsLoad()
hydrogen_battery = HydrogenBattery()
neighborhood_battery = NeighborhoodBattery()

global list_assets
list_assets = [
    solar_prod,
    wind_prod,
    ev_load,
    households_load,
    hydrogen_battery,
    neighborhood_battery,
]


def run_model():

    # --------------------------------------------------------------------------
    # 0) Chargement du fichier config.json
    # --------------------------------------------------------------------------

    with open("config.json", "r") as file:
        config_data = json.load(file)["model_config"]

    with open("assets_positions.json", "r") as file:
        assets_positions = json.load(file)

    # --------------------------------------------------------------------------
    # 1) Création et paramétrage du réseau
    # --------------------------------------------------------------------------
    net = pypsa.Network()
    snapshots = pd.date_range(config_data["date"], periods=24, freq="h")
    net.set_snapshots(snapshots)

    # Créez d'abord le bus de charge pour qu'il devienne le bus de référence

    net.add("Bus", "wind_bus", carrier="AC", v_nom=1)
    net.add("Bus", "load_bus", carrier="AC", v_nom=1, v_set=1)

    # Générateur grid_slack placé sur le bus de charge
    net.add(
        "Generator",
        "grid_slack",
        bus="load_bus",
        p_nom=1e6,  # Capacité très élevée
        slack=True,  # Générateur slack
        carrier="AC",
    )
    # Ligne reliant wind_bus à load_bus
    net.add(
        "Line",
        "wind_to_load",
        bus0="wind_bus",
        bus1="load_bus",
        x=0.1,
        r=0.001,
        s_nom=1000,
    )

    # On ajoute ensuite les loads

    for load in config_data["loads"]:
        net.add("Load", load["name"], bus="load_bus")
        net.loads_t.p_set[load["name"]] = list(
            np.array(load["p_set"])  # * assets_positions[load["name"]]["number"]
        )

    # On ajoute les générateurs
    for generator in config_data["generators"]:
        net.add(
            "Generator",
            generator["name"],
            bus="wind_bus",
            p_nom=generator["p_nom"],
            carrier=generator["carrier"],
            marginal_cost=generator["marginal_cost"],
        )
        net.generators_t.p_set[generator["name"]] = list(
            np.array(
                generator["p_set"]
            )  # * assets_positions[generator["name"]]["number"]
        )

    # On ajoute les batteries

    for battery in config_data["batteries"]:
        net.add(
            "StorageUnit",
            battery["name"],
            bus="load_bus",
            p_nom=battery["p_nom"] * assets_positions[battery["name"]]["number"],
            e_nom=battery["e_nom"] * assets_positions[battery["name"]]["number"],
            efficiency_store=0.95,
            efficiency_dispatch=0.95,
            standing_loss=0.001,
            carrier="AC",
        )
        net.storage_units_t.efficiency_store[battery["name"]] = battery[
            "efficiency_store"
        ]  # * assets_positions[generator["name"]]["number"]
        net.storage_units_t.p_set[battery["name"]] = battery["p_set"]

    # --------------------------------------------------------------------------
    # 2) Calcul manuel de la charge/décharge de la batterie
    # --------------------------------------------------------------------------

    # On initialise la charge initiale des batteries
    soc = {}
    for battery in config_data["batteries"]:
        soc[battery["name"]] = 0

    for t in snapshots:
        # On commence par calculer le surplus d'énergie entre production et consommation
        surplus = 0
        for generator in config_data["generators"]:
            surplus += net.generators_t.p_set[generator["name"]].loc[t]
        for load in config_data["loads"]:
            surplus -= net.loads_t.p_set[load["name"]].loc[t]
        # print(surplus)
        # S'il y a un surplus, il faut le mettre dans les batteries
        if surplus > 0:
            # Calcule des parts fixes du surplus
            part_nbhd = 0.75 * surplus
            part_h2 = 0.25 * surplus
            print(surplus, part_nbhd, part_h2)
            for battery in config_data["batteries"]:
                name = battery["name"]
                # Sélection de la quantité à charger selon le nom
                if name == "neighborhood":
                    to_charge = part_nbhd
                elif name == "hydrogen":
                    to_charge = part_h2
                else:
                    to_charge = 0.0

                # Caractéristiques de la batterie
                battery_power_max = net.storage_units.loc[name, "p_nom"]
                battery_energy_max = net.storage_units.loc[name, "e_nom"]
                eff_store = net.storage_units.loc[name, "efficiency_store"]

                # Puissance maximale que l’on peut injecter
                charge_power = min(to_charge, battery_power_max)

                # Vérifie l’espace restant et l’efficacité
                available_capacity = battery_energy_max - soc[name]
                max_charge_kW = available_capacity / eff_store
                if charge_power > max_charge_kW:
                    charge_power = max_charge_kW

                # Applique la charge
                net.storage_units_t.p_set.loc[t, name] = charge_power
                soc[name] += charge_power * eff_store
        else:
            for battery in config_data["batteries"]:
                name = battery["name"]
                battery_power_max = net.storage_units.loc[name, "p_nom"]
                eff_dispatch = net.storage_units.loc[name, "efficiency_dispatch"]

                deficit = abs(surplus)
                discharge_power = min(deficit, battery_power_max)

                max_discharge_out_kWh = soc[name] * eff_dispatch
                if discharge_power > max_discharge_out_kWh:
                    discharge_power = max_discharge_out_kWh

                surplus += discharge_power
                net.storage_units_t.p_set.loc[t, name] = -discharge_power
                soc[name] -= discharge_power / eff_dispatch

    # --------------------------------------------------------------------------
    # 3) Lancer un power flow (DC)
    # --------------------------------------------------------------------------
    net.lpf(snapshots=snapshots)

    # --------------------------------------------------------------------------
    # 4) Extraire et visualiser les résultats
    # --------------------------------------------------------------------------

    grid_flow = net.generators_t.p["grid_slack"]

    # blackout = load_draw - (production_wind + production_solar + batterie_flow)
    # blackout[blackout < 0] = 0

    data = {
        "GridSlack": grid_flow,
        # "Blackout": blackout
    }

    for load in config_data["loads"]:
        data[load["name"]] = net.loads_t.p[load["name"]]

    for generator in config_data["generators"]:
        data[generator["name"]] = net.generators_t.p[generator["name"]]

    for battery in config_data["batteries"]:
        data[battery["name"]] = net.storage_units_t.p[battery["name"]]

    return pd.DataFrame(data, index=snapshots)


# On ajoute les loads au résultat


# print(df_results)

# plt.plot(df_results.index, df_results["Load"], label="Load")
# plt.plot(df_results.index, df_results["Wind"], label="Wind")
# plt.plot(df_results.index, df_results["Solar"], label="Solar")
# plt.plot(df_results.index, df_results["Battery"], label="Battery (dispatch manuel)")
# plt.plot(df_results.index, df_results["Blackout"], label="Blackout")

# plt.title("Simulation PF avec batterie contrôlée manuellement (sans LOPF)")
# plt.xlabel("Heure")
# plt.ylabel("Puissance (kW)")
# plt.legend()
# plt.grid(True)
# plt.tight_layout()
# plt.show()

app = FastAPI()


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Autorise toutes les origines. Ajustez si nécessaire.
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/simulation/")
def read_root():
    return run_model()


@app.get("/get_date/")
def get_date():
    with open("config.json", "r") as file:
        config_data = json.load(file)
    return {"date": config_data["model_config"]["date"]}


@app.post("/change_date/")
def change_date(new: datetime.date):
    # Change the date value in the config file
    with open("config.json", "r") as file:
        config_data = json.load(file)
    config_data["model_config"]["date"] = new.strftime("%Y-%m-%d")
    with open("config.json", "w") as file:
        json.dump(config_data, file)
    # Change values of the assets
    t = []
    for asset in list_assets:
        a = asset.change_date(new)
        if a is not None:
            t = a
    return {(str(t))}


@app.get("/get_assets/")
def get_assets():
    with open("assets_positions.json") as file:
        positions = json.load(file)
    return positions


@app.post("/add_asset/")
def add_asset(name, lat, lng):
    with open("assets_positions.json", "r") as file:
        assets_positions = json.load(file)
    assets_positions[name]["number"] += 1
    assets_positions[name]["positions"].append({"lat": lat, "lng": lng})
    with open("assets_positions.json", "w") as file:
        json.dump(assets_positions, file)


@app.post("/setup_parameters/")
def setup_parameters(
    asset_type: str,
    asset_index: int,
    user_parameters: Optional[Dict[str, Any]] = Body(None),
):
    # Load default parameters
    with open("default_parameters.json", "r") as file:
        default_parameters = json.load(file)

    # Check if the asset type exists in defaults
    if asset_type not in default_parameters:
        raise HTTPException(status_code=400, detail=f"Unknown asset type: {asset_type}")

    # Load assets positions to update specific asset parameters
    with open("assets_positions.json", "r") as file:
        assets_positions = json.load(file)

    # Check if asset index exists
    if asset_index >= assets_positions[asset_type]["number"]:
        raise HTTPException(
            status_code=400, detail=f"Asset index out of range for {asset_type}"
        )

    # Get defaults for this asset type
    asset_defaults = default_parameters[asset_type]

    # If no user parameters provided, return current parameters or defaults if none exist
    if user_parameters is None:
        current_params = assets_positions[asset_type]["positions"][asset_index].get(
            "parameters", asset_defaults
        )
        return current_params

    # Merge user parameters with defaults (user values take precedence)
    final_parameters = {**asset_defaults, **user_parameters}

    # Store the parameters with the specific asset
    if "parameters" not in assets_positions[asset_type]["positions"][asset_index]:
        assets_positions[asset_type]["positions"][asset_index]["parameters"] = {}

    assets_positions[asset_type]["positions"][asset_index][
        "parameters"
    ] = final_parameters

    # Save back to file
    with open("assets_positions.json", "w") as file:
        json.dump(assets_positions, file)

    return final_parameters


@app.post("/remove_asset/")
def remove_asset(name: str, lat: str, lng: str):
    with open("assets_positions.json", "r") as file:
        assets_positions = json.load(file)

    # Convert string parameters to float for comparison
    lat_float = float(lat)
    lng_float = float(lng)

    # Find and remove the matching position
    for position in assets_positions[name]["positions"]:
        # Ensure position values are floats (convert if they're strings)
        pos_lat = float(position["lat"]) if isinstance(position["lat"], str) else position["lat"]
        pos_lng = float(position["lng"]) if isinstance(position["lng"], str) else position["lng"]

        # Compare with some tolerance for floating point precision
        if (abs(pos_lat - lat_float) < 1e-9 and
                abs(pos_lng - lng_float) < 1e-9):
            assets_positions[name]["positions"].remove(position)
            assets_positions[name]["number"] -= 1
            break

    with open("assets_positions.json", "w") as file:
        json.dump(assets_positions, file, indent=4)  # Added indent for better readability

    return {"status": "success"}


# print("hello world")
# run_model()
