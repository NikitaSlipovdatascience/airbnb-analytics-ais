from abc import ABC, abstractmethod

class Property(ABC):
    def __init__(self, listing_id, name, district, neighborhood,
                 base_price, minimum_nights, number_of_reviews,
                 reviews_per_month, distance_to_center):
        self._listing_id = listing_id
        self._name = name
        self._district = district
        self._neighborhood = neighborhood
        self.base_price = base_price
        self._minimum_nights = max(1, int(minimum_nights))
        self._number_of_reviews = int(number_of_reviews)
        self._reviews_per_month = float(reviews_per_month)
        self._distance_to_center = float(distance_to_center)

    @property
    def listing_id(self):
        return self._listing_id

    @property
    def name(self):
        return self._name

    @property
    def district(self):
        return self._district

    @property
    def neighborhood(self):
        return self._neighborhood

    @property
    def base_price(self):
        return self._base_price

    @base_price.setter
    def base_price(self, value):
        if value <= 0:
            raise ValueError("Базовая цена должна быть больше нуля")
        self._base_price = float(value)

    @property
    def minimum_nights(self):
        return self._minimum_nights

    @property
    def number_of_reviews(self):
        return self._number_of_reviews

    @property
    def reviews_per_month(self):
        return self._reviews_per_month

    @property
    def distance_to_center(self):
        return self._distance_to_center

    @property
    @abstractmethod
    def room_type(self):
        pass

    @abstractmethod
    def calculate_total_cost(self, nights):
        pass

    def __repr__(self):
        return f"<{self.room_type} #{self.listing_id}: {self.name[:30]} | {self.base_price}$/ночь>"


class EntireHome(Property):
    @property
    def room_type(self):
        return "Entire home/apt"

    def calculate_total_cost(self, nights):
        actual_nights = max(nights, self.minimum_nights)
        cleaning_fee = 45.0
        service_fee = self.base_price * actual_nights * 0.12
        return round(self.base_price * actual_nights + cleaning_fee + service_fee, 2)


class PrivateRoom(Property):
    @property
    def room_type(self):
        return "Private room"

    def calculate_total_cost(self, nights):
        actual_nights = max(nights, self.minimum_nights)
        cleaning_fee = 20.0
        service_fee = self.base_price * actual_nights * 0.08
        return round(self.base_price * actual_nights + cleaning_fee + service_fee, 2)


class SharedRoom(Property):
    @property
    def room_type(self):
        return "Shared room"

    def calculate_total_cost(self, nights):
        actual_nights = max(nights, self.minimum_nights)
        service_fee = self.base_price * actual_nights * 0.05
        return round(self.base_price * actual_nights + service_fee, 2)


def create_property_from_row(row):
    mapping = {
        "Entire home/apt": EntireHome,
        "Private room": PrivateRoom,
        "Shared room": SharedRoom
    }
    cls = mapping.get(row["room_type"], PrivateRoom)
    return cls(
        listing_id=int(row["listing_id"]),
        name=str(row["name"]),
        district=str(row["district"]),
        neighborhood=str(row["neighborhood"]),
        base_price=float(row["price"]),
        minimum_nights=int(row["minimum_nights"]),
        number_of_reviews=int(row["number_of_reviews"]),
        reviews_per_month=float(row["reviews_per_month"]),
        distance_to_center=float(row["distance_to_center"])
    )
