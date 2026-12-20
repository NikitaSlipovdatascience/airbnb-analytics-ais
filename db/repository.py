import os
import pandas as pd
import psycopg2
from dotenv import load_dotenv

load_dotenv()

class AirbnbRepository:
    def __init__(self):
        self.conn_params = dict(
            host=os.getenv("DB_HOST", "localhost"),
            port=os.getenv("DB_PORT", "5432"),
            dbname=os.getenv("DB_NAME", "airbnb_ais"),
            user=os.getenv("DB_USER", "postgres"),
            password=os.getenv("DB_PASSWORD", "postgres")
        )

    def _get_conn(self):
        return psycopg2.connect(**self.conn_params)

    def get_districts(self):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT district_name FROM districts ORDER BY 1")
            return [r[0] for r in cur.fetchall()]

    def get_property_types(self):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT type_name FROM property_types ORDER BY 1")
            return [r[0] for r in cur.fetchall()]

    def search_listings(self, district=None, room_type=None, max_price=None, limit=200):
        query = """
            SELECT 
                l.listing_id, l.name, d.district_name AS district, 
                n.neighbourhood_name AS neighborhood, pt.type_name AS room_type,
                l.price, l.minimum_nights, l.number_of_reviews, 
                l.reviews_per_month, l.latitude, l.longitude, h.host_name
            FROM listings l
            JOIN neighborhoods n ON l.neighborhood_id = n.neighborhood_id
            JOIN districts d ON n.district_id = d.district_id
            JOIN property_types pt ON l.type_id = pt.type_id
            JOIN hosts h ON l.host_id = h.host_id
            WHERE 1=1
        """
        params = []
        if district and district != "Все":
            query += " AND d.district_name = %s"
            params.append(district)
        if room_type and room_type != "Все":
            query += " AND pt.type_name = %s"
            params.append(room_type)
        if max_price is not None:
            query += " AND l.price <= %s"
            params.append(max_price)

        query += " ORDER BY l.number_of_reviews DESC LIMIT %s"
        params.append(limit)

        with self._get_conn() as conn:
            return pd.read_sql_query(query, conn, params=params)

    def find_guests(self, last_name="", limit=100):
        query = """
            SELECT guest_id, full_name, email, phone
            FROM guests
            WHERE SPLIT_PART(full_name, ' ', 2) ILIKE %s
            ORDER BY SPLIT_PART(full_name, ' ', 2), full_name
            LIMIT %s
        """
        with self._get_conn() as conn:
            return pd.read_sql_query(query, conn, params=[last_name + "%", limit])

    def add_guest(self, full_name, email, phone):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO guests (full_name, email, phone) VALUES (%s, %s, %s) RETURNING guest_id",
                (full_name, email, phone)
            )
            return cur.fetchone()[0]

    def add_listing(self, listing_id, name, host_id, district, neighborhood, room_type, price, min_nights):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute("INSERT INTO hosts (host_id, host_name) VALUES (%s, %s) ON CONFLICT DO NOTHING", (host_id, f"Host_{host_id}"))
            cur.execute("SELECT district_id FROM districts WHERE district_name = %s", (district,))
            district_id = cur.fetchone()[0]
            cur.execute(
                "INSERT INTO neighborhoods (neighbourhood_name, district_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
                (neighborhood, district_id)
            )
            cur.execute("SELECT neighborhood_id, district_id FROM neighborhoods WHERE neighbourhood_name = %s", (neighborhood,))
            n_id, real_district_id = cur.fetchone()
            if real_district_id != district_id:
                raise ValueError("Этот район относится к другому округу")

            cur.execute("SELECT type_id FROM property_types WHERE type_name = %s", (room_type,))
            t_id = cur.fetchone()[0]

            cur.execute(
                """INSERT INTO listings (listing_id, name, host_id, neighborhood_id, type_id, latitude, longitude, price, minimum_nights)
                   VALUES (%s, %s, %s, %s, %s, 40.7500, -73.9800, %s, %s)""",
                (listing_id, name, host_id, n_id, t_id, price, min_nights)
            )
            conn.commit()

    def update_listing_price(self, listing_id, new_price):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute("UPDATE listings SET price = %s WHERE listing_id = %s", (new_price, listing_id))
            conn.commit()

    def delete_listing(self, listing_id):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM listings WHERE listing_id = %s", (listing_id,))
            conn.commit()

    def create_booking(self, listing_id, guest_id, check_in, check_out, total_price):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """SELECT 1 FROM bookings
                   WHERE listing_id = %s AND status <> 'Cancelled'
                   AND check_in < %s AND check_out > %s""",
                (listing_id, check_out, check_in)
            )
            if cur.fetchone():
                raise ValueError("Объект уже забронирован на эти даты")
            cur.execute(
                """INSERT INTO bookings (listing_id, guest_id, check_in, check_out, total_price, status)
                   VALUES (%s, %s, %s, %s, %s, 'Confirmed')""",
                (listing_id, guest_id, check_in, check_out, total_price)
            )
            conn.commit()

    def update_booking_status(self, booking_id, new_status):
        with self._get_conn() as conn, conn.cursor() as cur:
            cur.execute("UPDATE bookings SET status = %s WHERE booking_id = %s", (new_status, booking_id))
            conn.commit()

    def get_booking_history(self, limit=100):
        query = """
            SELECT 
                bh.history_id, bh.booking_id, l.name AS listing_name, 
                g.full_name AS guest_name, bh.old_status, bh.new_status, 
                bh.changed_at, bh.comment
            FROM booking_history bh
            JOIN bookings b ON bh.booking_id = b.booking_id
            JOIN listings l ON b.listing_id = l.listing_id
            JOIN guests g ON b.guest_id = g.guest_id
            ORDER BY bh.changed_at DESC, bh.history_id DESC
            LIMIT %s
        """
        with self._get_conn() as conn:
            return pd.read_sql_query(query, conn, params=[limit])

    def get_district_kpi(self):
        with open("db/analytics.sql", "r", encoding="utf-8") as f:
            sql_blocks = f.read().split(";")
        with self._get_conn() as conn:
            return pd.read_sql_query(sql_blocks[0], conn)

    def get_monthly_dynamics(self):
        with open("db/analytics.sql", "r", encoding="utf-8") as f:
            sql_blocks = f.read().split(";")
        with self._get_conn() as conn:
            return pd.read_sql_query(sql_blocks[2], conn)
