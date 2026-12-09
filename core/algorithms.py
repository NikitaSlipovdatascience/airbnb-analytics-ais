import time

class CatalogManager:
    def __init__(self, items=None):
        self._items = items if items is not None else []

    @property
    def items(self):
        return self._items

    def add_item(self, item):
        self._items.append(item)

    def filter_properties(self, district=None, room_type=None, max_price=None, max_distance=None):
        result = []
        for item in self._items:
            if district and district != "Все" and item.district != district:
                continue
            if room_type and room_type != "Все" and item.room_type != room_type:
                continue
            if max_price is not None and item.base_price > max_price:
                continue
            if max_distance is not None and item.distance_to_center > max_distance:
                continue
            result.append(item)
        return result

    @staticmethod
    def insertion_sort(items, key="base_price", reverse=False):
        arr = list(items)
        start_time = time.perf_counter()

        for i in range(1, len(arr)):
            current_item = arr[i]
            current_val = getattr(current_item, key)
            j = i - 1

            while j >= 0:
                compare_val = getattr(arr[j], key)
                condition = (compare_val < current_val) if reverse else (compare_val > current_val)
                if condition:
                    arr[j + 1] = arr[j]
                    j -= 1
                else:
                    break

            arr[j + 1] = current_item

        elapsed_ms = (time.perf_counter() - start_time) * 1000
        return arr, round(elapsed_ms, 4)
