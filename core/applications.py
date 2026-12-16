import json
import os

from core.algorithms import CatalogManager


class Flat:
    def __init__(self, district, floor, area, rooms):
        if area <= 0 or rooms <= 0:
            raise ValueError("Площадь и число комнат должны быть больше нуля")
        self.district = district
        self.floor = floor
        self.area = area
        self.rooms = rooms

    def fits(self, wanted):
        same = self.floor == wanted.floor and self.rooms == wanted.rooms
        return same and abs(self.area - wanted.area) <= wanted.area * 0.1

    def __str__(self):
        return f"{self.district}, этаж {self.floor}, {self.area} м2, комнат: {self.rooms}"


class Application:
    def __init__(self, current, wanted):
        self.current = current
        self.wanted = wanted

    @property
    def district(self):
        return self.current.district

    @property
    def floor(self):
        return self.current.floor

    @property
    def area(self):
        return self.current.area

    @property
    def rooms(self):
        return self.current.rooms

    def matches(self, other):
        return other.current.fits(self.wanted) and self.current.fits(other.wanted)

    def __str__(self):
        return f"Имеется: {self.current}\n   Требуется: {self.wanted}"


class ApplicationFile:
    def __init__(self, path="data/applications.json"):
        self.path = path
        self.items = []
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for row in json.load(f):
                    self.items.append(Application(Flat(**row["current"]), Flat(**row["wanted"])))

    def save(self):
        data = [{"current": vars(a.current), "wanted": vars(a.wanted)} for a in self.items]
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def submit(self, application):
        for card in self.items:
            if application.matches(card):
                self.items.remove(card)
                self.save()
                return card
        self.items.append(application)
        self.save()
        return None

    def sorted_by(self, key):
        items, _ = CatalogManager.insertion_sort(self.items, key=key)
        return items
