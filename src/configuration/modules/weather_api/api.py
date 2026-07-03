import datetime
import datetime as dt
import json
import re
import requests
import numpy as np
import math
import os
import pandas as pd
from pytz import timezone
from skyfield import almanac
from skyfield.api import N, W, wgs84, load
from skyfield.framelib import ecliptic_frame
from skyfield.api import Topos
import sys
sys.stdout.reconfigure(encoding='utf-8')
class WeatherAPIMeta(type):  # Assurez-vous que WeatherAPIMeta hérite de type
    """
    Meta class allowing to use the Singleton design pattern
    Code based on this method : https://refactoring.guru/fr/design-patterns/singleton/
    """
    _instances = {}
    
    def __call__(cls, *args, **kwds):
        if cls not in cls._instances:
            instance = super().__call__(*args, **kwds)
            cls._instances[cls] = instance
        return cls._instances[cls]
    
class WeatherAPI(metaclass=WeatherAPIMeta):
    """
    Class used to access the Weather API provided by the KNMI
    This class is at least used by the SolarPV and WindTurbine classes
    ...
    Attributes
    ----------
    apiURL : str, searched in the conf file
        the url of the API
    apiKey : static str, searched in conf file
        the API Key
    """
    def __init__(self):
        """
        This function initializes the weather API (provided by KNMI)
        by searching in the config file for the API URL and Key
        """
        with open('config.json', 'r') as file:
            config_data = json.load(file)
        self.__apiURL = config_data["app_config"]["api"]["api_url"]
        self.__headers = {"Authorization": config_data["app_config"]["api"]["api_key"]}
        self.__coords = config_data["app_config"]["api"]["api_station"]
    
    def getSunshinePercentage(self, begin: datetime.datetime, end : datetime.datetime, interval : datetime.timedelta):
        """
        Parameters : 
        begin : time.time
            start point of the data to provide
        end : time.time
            end point of the data to provide
        interval : time.time
            time interval between two weather datas 
        """
        # Constructing the parameters
        params = {
            "coords" : self.__coords,
            "datetime" : begin.strftime("%Y-%m-%dT%H:%M:%SZ") + "/" + end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "parameter-name": "sq_10"
        }
        data_sunchine = self.__make_api_call(params=params, url_complement="/position")
        data_sunchine = (data_sunchine * 1.0) / 10
        return self.__adjust_data_size(data_sunchine, interval)
    
    def getTemperatureCelcius(self, begin : datetime.datetime, end : datetime.datetime, interval : datetime.timedelta):
        """
        Function that returns the temperature of the air on a given period 
        Parameters : 
        begin : time.time
            start point of the data to provide
        end : time.time
            end point of the data to provide
        interval : time.time
            time interval between two weather datas 
        """
        params = {
            "coords" : self.__coords,
            "datetime" : begin.strftime("%Y-%m-%dT%H:%M:%SZ") + "/" + end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "parameter-name": "t_dryb_10"
        }
        data_temperature = self.__make_api_call(params=params, url_complement="/position")
        return self.__adjust_data_size(data_temperature, interval)
    
    def dms_to_decimal(dms_angle):
        """
        Convertit un Angle (de type skyfield.angle.Angle) en degrés décimaux.
        """
        degrees, minutes, seconds = dms_angle.dms()
        sign = -1 if degrees < 0 else 1
        return sign * (abs(degrees) + minutes / 60 + seconds / 3600)
    def getSolarMouvement(self, begin, end, interval):
        """
        Function returns the sun's angle for the given time (altitude and azimuth) in degrees.
        """
        # Load planetary ephemeris
        eph = load('de421.bsp')
        sun, earth = eph['sun'], eph['earth']
        
        # Define your location (Eelde) and time (each time run the code)
        location = wgs84.latlon(53.1346105, 6.5633884)
        
        ts = load.timescale()
                # Initialize the list to hold results
        sun_altitude = []
        sun_azimuth = []
        # Loop through time intervals ---> Convert current time to Skyfield time
        current_time = begin
        while current_time <= end:
            sf_time = ts.utc(current_time.year, current_time.month, current_time.day, current_time.hour, current_time.minute, current_time.second)
            current_time += interval
            # Observer position at given time
            observer = earth + location  # Associe la Terre et la position de Eden
            # Compute the position of the Sun
            astro = observer.at(sf_time).observe(sun).apparent()
            # Convert observer position to altitude (height of the sun above the ground) and azimuth (direction of the sun (horizontal) where it comes from)
            altitude, azimuth, _ = astro.altaz()
            # Convert to decimal degrees
            altitude = WeatherAPI.dms_to_decimal(altitude)
            azimuth = WeatherAPI.dms_to_decimal(azimuth)
            # Store altitude and azimuth
            sun_altitude.append(altitude)
            sun_azimuth.append(azimuth)
        
        # Return the formatted altitude and azimuth
        return np.array(sun_altitude), np.array(sun_azimuth)
        
    """
    Test Function
    altitude, azimuth = SolarMouvement()
    print(f"Altitude: {altitude:.2f}°, Azimuth: {azimuth:.2f}°")
    """
    
    def __adjust_data_size(self, data : np.ndarray[float], interval : datetime.timedelta):
        """
        This function converts a table of 10 min interval into a table of a given time interval
        TODO : Handle the case where the target interval is less than 10 min
        TODO : If time, handle any source time interval (not only 10 min)
        """
        number_of_values = math.floor(interval.total_seconds() / 600)
        actual_data_size = data.shape[0]
        wanted_size = math.ceil((actual_data_size * 1.0)/number_of_values) * number_of_values
        complete_table = np.repeat(data[-1], (wanted_size-actual_data_size))
        data = np.concatenate((data, complete_table))
        data = np.mean(data.reshape(-1, number_of_values), axis=1)
        return data
    
    def __filter_none_api_results(self, result):
        print(type(result))
        if type(result) != float:
            return 0
        else :
            return result
    
    def __make_api_call(self, params : dict[str, any], url_complement : str) -> np.ndarray:
        filename = params["datetime"].replace("/", "_").replace(":", "-") + ".npy"
        coords = params["coords"].replace("(", "_").replace(" ", "_").replace(")", "_")
        if "cache" not in os.listdir():
            os.mkdir("cache")
        if params["parameter-name"] not in os.listdir("cache"):
            os.mkdir("cache/" + params["parameter-name"])
        if coords not in os.listdir("cache/" + params["parameter-name"]):
            os.mkdir("cache/" + params["parameter-name"] + "/" + coords)
        if  filename not in os.listdir("cache/" + params["parameter-name"] + "/" + coords):
            r = requests.get(self.__apiURL + url_complement, params, headers=self.__headers)
            r.raise_for_status()
            result = np.array(r.json()["ranges"][params["parameter-name"]]["values"])
            # Ensure that there is no None data
            vfunc = np.vectorize(self.__filter_none_api_results)
            result = vfunc(result)
            # Save in a cache file
            # to_save = pd.DataFrame(result)
            np.save("cache/" + params["parameter-name"] + "/" + coords + "/" + filename, result)
            # to_save.to_csv("cache/" + params["parameter-name"] + "/" + coords + "/" + filename, sep=";")
            return result
        else:
            result = np.load("cache/" + params["parameter-name"] + "/" + coords + "/" + filename)
            return result

    def getWindSpeed(self, begin: datetime.datetime, end: datetime.datetime, interval: datetime.timedelta):
        """
        Parameters :
        begin : time.time
            start point of the data to provide
        end : time.time
            end point of the data to provide
        interval : time.time
            time interval between two weather datas
        """
        # Constructing the parameters
        params = {
            "coords": self.__coords,
            "datetime": begin.strftime("%Y-%m-%dT%H:%M:%SZ") + "/" + end.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "parameter-name": "ff_10m_10"
        }
        # Constructing the header
        r = requests.get(self.__apiURL + "/position", params, headers=self.__headers)
        # verify if there is no error while calling api
        r.raise_for_status()
        # Get the data into a numpy array
        data_windspeed = np.array(r.json()["ranges"]["ff_10m_10"]["values"])
        # Ensure that there is no None data
        # vfunc = np.vectorize(self.__filter_none_api_results)
        # data_windspeed = vfunc(data_windspeed)
        # data_windspeed = (data_windspeed * 1.0) / 10
        return self.__adjust_data_size(data_windspeed, interval)