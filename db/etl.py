import os
import random
from datetime import datetime, timedelta
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from dotenv import load_dotenv

load_dotenv()

def get_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        dbname=os.getenv("DB_NAME", "airbnb_ais"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "postgres")
    )

def run_etl():
    conn = get_connection()
    cur = conn.cursor()

    print("1. Применяем схему БД (db/schema.sql)...")
    with open("db/schema.sql", "r", encoding="utf-8") as f:
        cur.execute(f.read())
    conn.commit()

    print("2. Читаем и очищаем датасет data/AB_NYC_2019.csv...")
    df = pd.read_csv("data/AB_NYC_2019.csv")
    
    df = df.dropna(subset=["name", "host_name", "neighbourhood", "neighbourhood_group", "room_type", "price"])
    df = df[(df["price"] >= 20) & (df["price"] <= 2000)]
    df["reviews_per_month"] = df["reviews_per_month"].fillna(0.0)
    df["last_review"] = pd.to_datetime(df["last_review"], errors="coerce").dt.date
    
    df = df.sample(n=min(5000, len(df)), random_state=42).reset_index(drop=True)

    print("3. Заполняем справочники (Hosts, Neighborhoods, PropertyTypes, Amenities)...")
    # Hosts
    hosts_df = df[["host_id", "host_name"]].drop_duplicates(subset=["host_id"])
    execute_values(
        cur,
        "INSERT INTO hosts (host_id, host_name) VALUES %s ON CONFLICT DO NOTHING",
        list(hosts_df.itertuples(index=False, name=None))
    )

    # Districts
    execute_values(
        cur,
        "INSERT INTO districts (district_name) VALUES %s",
        [(d,) for d in df["neighbourhood_group"].unique()]
    )
    cur.execute("SELECT district_name, district_id FROM districts")
    district_map = {r[0]: r[1] for r in cur.fetchall()}

    # Neighborhoods
    neigh_df = df[["neighbourhood", "neighbourhood_group"]].drop_duplicates(subset=["neighbourhood"])
    execute_values(
        cur,
        "INSERT INTO neighborhoods (neighbourhood_name, district_id) VALUES %s",
        [(row.neighbourhood, district_map[row.neighbourhood_group]) for row in neigh_df.itertuples()]
    )
    cur.execute("SELECT neighbourhood_name, neighborhood_id FROM neighborhoods")
    neigh_map = {r[0]: r[1] for r in cur.fetchall()}

    # PropertyTypes
    types_list = [(t,) for t in df["room_type"].unique()]
    execute_values(
        cur,
        "INSERT INTO property_types (type_name) VALUES %s ON CONFLICT DO NOTHING",
        types_list
    )
    cur.execute("SELECT type_name, type_id FROM property_types")
    type_map = {r[0]: r[1] for r in cur.fetchall()}

    # Amenities
    amenities_names = ["Wi-Fi", "Кухня", "Кондиционер", "Отопление", "Стиральная машина", "Рабочее место", "Бесплатная парковка", "ТВ"]
    execute_values(cur, "INSERT INTO amenities (amenity_name) VALUES %s", [(a,) for a in amenities_names])
    cur.execute("SELECT amenity_id FROM amenities")
    amenity_ids = [r[0] for r in cur.fetchall()]

    print("4. Загружаем объекты недвижимости (Listings) и связи M:N...")
    listings_records = []
    for row in df.itertuples():
        n_id = neigh_map[row.neighbourhood]
        t_id = type_map[row.room_type]
        last_rev = None if pd.isna(row.last_review) else row.last_review
        listings_records.append((
            int(row.id), str(row.name)[:250], int(row.host_id), n_id, t_id,
            float(row.latitude), float(row.longitude), float(row.price),
            int(row.minimum_nights), int(row.number_of_reviews), last_rev,
            float(row.reviews_per_month), int(row.availability_365)
        ))

    execute_values(
        cur,
        """INSERT INTO listings 
           (listing_id, name, host_id, neighborhood_id, type_id, latitude, longitude, 
            price, minimum_nights, number_of_reviews, last_review, reviews_per_month, availability_365) 
           VALUES %s""",
        listings_records
    )

    listing_amenities_records = []
    for rec in listings_records:
        l_id = rec[0]
        chosen = random.sample(amenity_ids, k=random.randint(3, 6))
        for a_id in chosen:
            listing_amenities_records.append((l_id, a_id))
    execute_values(cur, "INSERT INTO listing_amenities (listing_id, amenity_id) VALUES %s", listing_amenities_records)

    print("5. Генерируем клиентов (Guests) и историю бронирований (Bookings)...")
    first_names = ["Алексей", "Мария", "Дмитрий", "Елена", "Сергей", "Анна", "Иван", "Ольга", "Максим", "Наталья"]
    last_names = ["Смирнов", "Иванов", "Кузнецов", "Соколов", "Попов", "Лебедев", "Козлов", "Новиков", "Морозов", "Волков"]
    
    guests_records = []
    for i in range(1, 501):
        full_name = f"{random.choice(first_names)} {random.choice(last_names)}"
        email = f"guest_{i}@example.com"
        phone = f"+7-9{random.randint(10, 99)}-{random.randint(100, 999)}-{random.randint(10, 99)}-{random.randint(10, 99)}"
        guests_records.append((full_name, email, phone))
    execute_values(cur, "INSERT INTO guests (full_name, email, phone) VALUES %s", guests_records)

    cur.execute("SELECT guest_id FROM guests")
    guest_ids = [r[0] for r in cur.fetchall()]

    bookings_records = []
    base_date = datetime(2026, 1, 1).date()
    statuses = ["Completed", "Completed", "Completed", "Confirmed", "Cancelled"]
    
    for _ in range(3000):
        listing = random.choice(listings_records)
        l_id, price, min_nights = listing[0], listing[7], listing[8]
        g_id = random.choice(guest_ids)
        
        days_offset = random.randint(0, 330)
        check_in = base_date + timedelta(days=days_offset)
        nights = max(min_nights, random.randint(1, 7))
        check_out = check_in + timedelta(days=nights)
        
        discount = random.choice([True, False, False])
        final_price = round(price * nights * (0.9 if discount else 1.0), 2)
        status = random.choice(statuses)
        
        bookings_records.append((l_id, g_id, check_in, check_out, final_price, status, discount))

    execute_values(
        cur,
        """INSERT INTO bookings (listing_id, guest_id, check_in, check_out, total_price, status, discount_applied)
           VALUES %s""",
        bookings_records
    )

    conn.commit()
    cur.close()
    conn.close()
    print("Готово! База данных успешно развернута и наполнена.")

if __name__ == "__main__":
    run_etl()
