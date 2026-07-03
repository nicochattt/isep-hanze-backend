from src.configuration.basic_asset import BasicAsset
import json
from datetime import datetime

class NeighborhoodBattery(BasicAsset):
    def change_date(self, new_date):
        with open("config.json", "r") as file:
            config_data = json.load(file)

        # Définir l'efficacité selon la saison
        if new_date.month in [4, 5, 6, 7, 8, 9, 10]:  # Mois chauds (été)
            efficiency_store = 0.95  # Batterie presque optimale
        else:  # Mois froids (hiver)
            efficiency_store = 0.80  # Plus de perte, moins de stockage

        # Met à jour la configuration de la batterie
        for battery in config_data["model_config"]["batteries"]:
            if battery.get("name") == "neighborhood":
                battery["capacity_kWh"] = battery.get("capacity_kWh", 100)  # valeur par défaut si non définie
                battery["efficiency_store"] = efficiency_store
                break

        # Sauvegarde les modifications
        with open("config.json", "w") as file:
            json.dump(config_data, file, indent=2)

    def add_assets(self, n=1):
        # A implémenter
        pass

    def remove_assets(self, n=1):
        # A implémenter
        pass
