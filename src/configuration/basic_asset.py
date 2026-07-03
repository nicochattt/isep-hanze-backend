from abc import ABC, abstractmethod

class BasicAsset(ABC):
    @abstractmethod
    def change_date(self, new_date):
        pass

    @abstractmethod
    def add_assets(self, n=1):
        pass

    @abstractmethod
    def remove_assets(self, n=1):
        pass