import sys
import os

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from db.repository import AirbnbRepository
from core.models import create_property_from_row
from core.algorithms import CatalogManager
from core.applications import Application, ApplicationFile, Flat
from ml.predictor import PriceEstimator

def load_catalog(repo, limit=500):
    df = repo.search_listings(limit=limit)
    df["distance_to_center"] = PriceEstimator.calculate_distance(df["latitude"], df["longitude"])
    items = [create_property_from_row(row) for _, row in df.iterrows()]
    return CatalogManager(items)

def print_properties(items, limit=10):
    print("-" * 105)
    print(f"{'ID':<10} | {'Тип жилья':<16} | {'Округ':<14} | {'Цена/ночь':<10} | {'До центра':<10} | {'Отзывы':<7} | {'Название'}")
    print("-" * 105)
    for p in items[:limit]:
        print(f"{p.listing_id:<10} | {p.room_type:<16} | {p.district:<14} | {p.base_price:<9.2f}$ | {p.distance_to_center:<8.2f}км | {p.number_of_reviews:<7} | {p.name[:28]}")
    print("-" * 105)

def benchmark_sorting(manager):
    print("\nЗамер времени сортировки прямым включением:")
    sizes = list((100, 500, 1000, 2000))
    for size in sizes:
        subset = manager.items[:size]
        _, elapsed_ms = CatalogManager.insertion_sort(subset, key="base_price")
        print(f"Элементов: {size:<5} | Время: {elapsed_ms:>10.4f} мс")

def input_flat(title):
    print(title)
    district = input("  Район: ").strip()
    floor = int(input("  Этаж: "))
    area = float(input("  Площадь, м2: ").replace(",", "."))
    rooms = int(input("  Комнат: "))
    return Flat(district, floor, area, rooms)

def print_applications(items):
    if not items:
        print("Картотека пуста")
    for number, application in enumerate(items, 1):
        print(f"{number}. {application}")

def add_application(applications):
    try:
        current = input_flat("Имеющаяся квартира")
        wanted = input_flat("Требуемая квартира")
    except ValueError as error:
        print(f"Ошибка ввода: {error}")
        return
    found = applications.submit(Application(current, wanted))
    if found:
        print("Найден подходящий вариант, карточка удалена из картотеки:")
        print(found)
    else:
        print("Подходящего варианта нет, заявка добавлена в картотеку")

def sort_applications(applications):
    print("Поле: 1 - Район, 2 - Этаж, 3 - Площадь, 4 - Комнаты")
    key_map = {"1": "district", "2": "floor", "3": "area", "4": "rooms"}
    key = key_map.get(input("Выбор: ").strip(), "area")
    print_applications(applications.sorted_by(key))

def main():
    repo = AirbnbRepository()
    estimator = PriceEstimator()
    applications = ApplicationFile()
    print("Загрузка данных в каталог...")
    manager = load_catalog(repo, limit=2000)
    print(f"Загружено объектов: {len(manager.items)}")

    while True:
        print("\nМеню системы подбора и оценки недвижимости:")
        print("1. Вывести первые 10 объектов")
        print("2. Поиск и сортировка прямым включением")
        print("3. Расчет итоговой стоимости проживания (полиморфизм)")
        print("4. Оценка рыночной цены объекта (CatBoost)")
        print("5. Замер скорости сортировки на разных объемах")
        print("6. Подать заявку на квартиру")
        print("7. Сортировка заявок")
        print("8. Вся картотека заявок")
        print("0. Выход")

        choice = input("Выберите действие: ").strip()

        if choice == "1":
            print_properties(manager.items, limit=10)

        elif choice == "2":
            district = input("Округ (Manhattan / Brooklyn / Queens или Enter для всех): ").strip() or "Все"
            max_p_str = input("Максимальная цена ($ или Enter без ограничения): ").strip()
            max_price = float(max_p_str) if max_p_str else None

            filtered = manager.filter_properties(district=district, max_price=max_price)
            print(f"Найдено объектов: {len(filtered)}")

            if filtered:
                print("Поле сортировки: 1 - Цена, 2 - Расстояние до центра, 3 - Отзывы")
                s_choice = input("Выбор (1/2/3): ").strip()
                key_map = {"1": "base_price", "2": "distance_to_center", "3": "number_of_reviews"}
                sort_key = key_map.get(s_choice, "base_price")
                rev = input("По убыванию? (y/n): ").strip().lower() == "y"

                sorted_items, elapsed_ms = CatalogManager.insertion_sort(filtered, key=sort_key, reverse=rev)
                print(f"Отсортировано за {elapsed_ms} мс:")
                print_properties(sorted_items, limit=10)

        elif choice == "3":
            nights = int(input("Количество ночей: ").strip() or 3)
            sample = manager.items[:5]
            print(f"\nИтоговая стоимость на {nights} ноч.:")
            for p in sample:
                total = p.calculate_total_cost(nights)
                print(f"ID {p.listing_id} [{p.room_type}] | База: {p.base_price}$/ночь (мин. {p.minimum_nights} н.) -> Итого: {total}$")

        elif choice == "4":
            idx = int(input(f"Номер объекта в списке (0 - {len(manager.items)-1}): ").strip() or 0)
            prop = manager.items[idx]
            pred_price = estimator.predict_price(prop)
            explanation = estimator.explain_prediction(prop)

            print(f"\nОбъект: {prop.name} ({prop.district}, {prop.room_type})")
            print(f"Цена владельца: {prop.base_price}$/ночь")
            print(f"Рекомендуемая цена: {pred_price}$/ночь")
            print(f"Средняя базовая цена: {explanation['base_price']}$")
            print("Влияние параметров:")
            for feat, val in explanation["contributions"].items():
                if abs(val) >= 1.0:
                    sign = "+" if val > 0 else ""
                    print(f"  {feat:<20}: {sign}{val}$")

        elif choice == "5":
            benchmark_sorting(manager)

        elif choice == "6":
            add_application(applications)

        elif choice == "7":
            sort_applications(applications)

        elif choice == "8":
            print_applications(applications.items)

        elif choice == "0":
            break

if __name__ == "__main__":
    main()
