from src.configuration.basic_asset import BasicAsset
import datetime
import json
import numpy as np
import calendar


class EvLoad(BasicAsset):
    def __init__(self):
        """
        Initialisation of the electric vehicle with its technical parameters
        """
        # Read configuration file
        with open("config.json", "r") as file:
            config_data = json.load(file)

        # Number of vehicles (default 1)
        self.__ev_quantity = 1

        # Technical parameters
        self.ENERGY_CONSUMPTION_PER_KM = 0.137  # kWh/km
        self.BATTERY_CAPACITY = 57.5  # kWh
        self.CHARGING_LOSS = 0.05  # 5% losses
        self.BATTERY_EFFICIENCY = 0.95  # 95% efficiency
        self.HOME_CHARGE_POWER = 3.7  # kW
        self.PUBLIC_CHARGE_POWER = 11.5  # kW
        self.HOME_CHARGE_RATIO = 0.7  # 70% of vehicles charging at home

        # Distances according to the scenario
        self.WORK_DISTANCE = 50  # km (aller-retour to work)
        self.WEEKEND_DISTANCE = 100  # km (weekend)
        self.HOLIDAY_DISTANCE = 200  # km (holiday)

    def get_holiday_periods(self, year):
        """
        Return holiday periods for a given year.
        """
        return [
            (datetime.date(year, 7, 1), datetime.date(year, 8, 31)),  # Summer holiday
            (datetime.date(year, 12, 20), datetime.date(year + 1, 1, 5)),  # Christmas holiday
        ]
    def is_holiday(self, date):
        """
        Verify if a date is in a holiday period"""
        year = date.year  # extract year directly from the date
        holiday_periods = self.get_holiday_periods(year)
        for start_date, end_date in holiday_periods:
            if start_date <= date <= end_date:
                return True
        return False

    def get_seasonal_adjustment(self, date):
        """
        Return a seasonal adjustment factor:
        +15% in winter (21 Dec – 21 Mar)
        -5% in summer (21 Jun – 21 Sep)
        """
        year = date.year
        winter_start = datetime.date(year - 1, 12, 21)
        winter_end = datetime.date(year, 3, 21)

        summer_start = datetime.date(year, 6, 21)
        summer_end = datetime.date(year, 9, 21)

        # Handle cross-year for winter (e.g., Jan/Feb in year X)
        if date >= winter_start or date <= winter_end:
            return 1.15  # +15% in winter
        elif summer_start <= date <= summer_end:
            return 0.95  # -5% in summer
        else:
            return 1.0  # No adjustment


    def get_daily_distance(self, date):
        """Calculate the distance traveled according to the day"""
        # Verify if it's the weekend (5=saturday, 6=sunday)
        is_weekend = date.weekday() >= 5

        # Verify if it's a holiday period
        if self.is_holiday(date):
            return self.HOLIDAY_DISTANCE
        elif is_weekend:
            return self.WEEKEND_DISTANCE
        else:
            return self.WORK_DISTANCE

    def calculate_charging_profile(self, date):
        """Calculate the charging profile for the day based on the distance traveled"""
        daily_distance = self.get_daily_distance(date)
        seasonal_factor = self.get_seasonal_adjustment(date)
        # Calculate the energy needed for the day
        energy_needed = (
            daily_distance
            * self.ENERGY_CONSUMPTION_PER_KM
            / (1 - self.CHARGING_LOSS)
            / self.BATTERY_EFFICIENCY
            * seasonal_factor
        )

        # Create an hourly profile (24h) initialized to 0
        hourly_profile = [0.0] * 24

        if daily_distance == self.WORK_DISTANCE:
            # Work day: charge mainly in the evening
            charging_start = 18  # 18h (6pm)
            charging_hours = int(np.ceil(energy_needed / self.HOME_CHARGE_POWER))

            for h in range(charging_hours):
                if charging_start + h < 24:
                    hourly_profile[charging_start + h] = self.HOME_CHARGE_POWER

        elif daily_distance == self.WEEKEND_DISTANCE:
            # Weekend: charge mainly in the evening
            charging_start = 19  # 19h
            charging_hours = int(np.ceil(energy_needed / self.HOME_CHARGE_POWER))

            for h in range(charging_hours):
                if charging_start + h < 24:
                    hourly_profile[charging_start + h] = self.HOME_CHARGE_POWER
                else:
                    # Continue tomorrow morning if necessary
                    hourly_profile[h - (24 - charging_start)] = self.HOME_CHARGE_POWER

        elif daily_distance == self.HOLIDAY_DISTANCE:
            # Holiday: charge partly at public charging stations, then at home
            public_energy = energy_needed * 0.4  # 40% in public station
            home_energy = energy_needed * 0.6  # 60% at home

            # Charge at public stations during the day
            public_hours = int(np.ceil(public_energy / self.PUBLIC_CHARGE_POWER))
            for h in range(public_hours):
                if 12 + h < 16:  # De 12h à 16h
                    hourly_profile[12 + h] = self.PUBLIC_CHARGE_POWER

            # Charge at home in the evening
            home_hours = int(np.ceil(home_energy / self.HOME_CHARGE_POWER))
            for h in range(home_hours):
                if 20 + h < 24:  # from 20h to midnight
                    hourly_profile[20 + h] = self.HOME_CHARGE_POWER
                else:
                    # Continue the next day morning if necessary
                    hourly_profile[h - (24 - 20)] = self.HOME_CHARGE_POWER

        return hourly_profile

    def change_date(self, new_date):
        """
        Updates the electric vehicle's charging profile based on the date
        """
        # Calculate the charging profile
        charging_profile = self.calculate_charging_profile(new_date)

        # Multiply by the number of vehicles, assuming the same profile for all
        ev_profile = [power * self.__ev_quantity for power in charging_profile]

        # Update the configuration file
        with open("config.json", "r") as file:
            config_data = json.load(file)

        # Search the index of the electric vehicle load
        ev_index = -1
        for i, load in enumerate(config_data["model_config"]["loads"]):
            if load["name"] == "ev":
                ev_index = i
                break

        # Update the load profile in the configuration
        if ev_index >= 0:
            config_data["model_config"]["loads"][ev_index]["p_set"] = ev_profile

        # Save the updated configuration
        with open("config.json", "w") as file:
            json.dump(config_data, file)

    def add_assets(self, n=1):
        pass

    def remove_assets(self, n=1):
        pass

    def get_quantity(self):
        """Return the number of electric vehicles"""
        return self.__ev_quantity
