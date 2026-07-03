import pypsa
import pandas as pd
import matplotlib.pyplot as plt

class NetworkManager:
    def __init__(self, start_date="2025-01-01", periods=24, freq="h"):
        self.network = pypsa.Network()
        self.snapshots = pd.date_range(start_date, periods=periods, freq=freq)
        self.network.set_snapshots(self.snapshots)

    def simulate_battery(self):
        battery_power_max = self.network.storage_units.loc["battery1", "p_nom"]
        battery_energy_max = self.network.storage_units.loc["battery1", "e_nom"]
        eff_store = self.network.storage_units.loc["battery1", "efficiency_store"]
        eff_dispatch = self.network.storage_units.loc["battery1", "efficiency_dispatch"]

        soc = 0.0 
        for t in self.snapshots:
            load_t = self.network.loads_t.p_set["house_demand"].loc[t]
            wind_t = self.network.generators_t.p_set["wind_turbine"].loc[t]
            solar_t = self.network.generators_t.p_set["pv_panel"].loc[t]
            surplus = (wind_t + solar_t) - load_t

            if surplus > 0:
                charge_power = min(surplus, battery_power_max)
                available_capacity = battery_energy_max - soc
                max_charge_power = available_capacity / eff_store
                if charge_power > max_charge_power:
                    charge_power = max_charge_power
                self.network.storage_units_t.p_set.loc[t, "battery1"] = -charge_power
                soc += charge_power * eff_store
            else:
                deficit = abs(surplus)
                discharge_power = min(deficit, battery_power_max)
                max_discharge_out = soc * eff_dispatch
                if discharge_power > max_discharge_out:
                    discharge_power = max_discharge_out
                self.network.storage_units_t.p_set.loc[t, "battery1"] = discharge_power
                soc -= discharge_power / eff_dispatch
    def run_power_flow(self):
        self.network.lpf(snapshots=self.snapshots)

    def extract_results(self):
        production_wind   = self.network.generators_t.p["wind_turbine"]
        production_solar  = self.network.generators_t.p["pv_panel"]
        battery_flow      = self.network.storage_units_t.p["battery1"].fillna(0)
        load_draw         = self.network.loads_t.p["house_demand"]
        grid_flow         = self.network.generators_t.p["grid_slack"]

        blackout = load_draw - (production_wind + production_solar + battery_flow)
        blackout[blackout < 0] = 0

        df_results = pd.DataFrame({
            "Load": load_draw,
            "Wind": production_wind,
            "Solar": production_solar,
            "Battery": battery_flow,
            "GridSlack": grid_flow,
            "Blackout": blackout
        }, index=self.snapshots)
        return df_results

    def plot_results(self, df_results):
        plt.plot(df_results.index, df_results["Load"], label="Load")
        plt.plot(df_results.index, df_results["Wind"], label="Wind")
        plt.plot(df_results.index, df_results["Solar"], label="Solar")
        plt.plot(df_results.index, df_results["Battery"], label="Battery (dispatch manuel)")
        plt.plot(df_results.index, df_results["Blackout"], label="Blackout")
        plt.title("Simulation PF avec batterie contrôlée manuellement (sans LOPF)")
        plt.xlabel("Heure")
        plt.ylabel("Puissance (kW)")
        plt.legend()
        plt.grid(True)
        plt.tight_layout()
        plt.show()