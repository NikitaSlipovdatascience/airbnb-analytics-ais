import os
import sys
from datetime import datetime
from tkinter import messagebox, ttk

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

from core.algorithms import CatalogManager
from core.models import create_property_from_row
from db.repository import AirbnbRepository
from ml.predictor import PriceEstimator


class DesktopApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("АИС краткосрочной аренды жилья")
        self.geometry("1200x750")
        self.repo = AirbnbRepository()
        self.estimator = PriceEstimator()
        self.properties = {}
        self.districts = self.repo.get_districts()
        self.types = self.repo.get_property_types()

        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", rowheight=26)

        self.tabs = tabs = ctk.CTkTabview(self)
        tabs.pack(fill="both", expand=True, padx=10, pady=10)
        self.build_catalog(tabs.add("Каталог и бронирование"))
        self.build_crud(tabs.add("Объекты"))
        self.build_guests(tabs.add("Гости"))
        self.build_history(tabs.add("Журнал операций"))
        self.build_analytics(tabs.add("Аналитика"))
        self.load_guests()

        self.load_catalog()
        self.load_history()
        self.load_analytics()

    def report_callback_exception(self, exc, value, trace):
        messagebox.showerror("Ошибка", str(value))

    def make_row(self, parent):
        frame = ctk.CTkFrame(parent, fg_color="transparent")
        frame.pack(fill="x", pady=4)
        return frame

    def make_entry(self, parent, text, width=130):
        entry = ctk.CTkEntry(parent, placeholder_text=text, width=width)
        entry.pack(side="left", padx=4)
        return entry

    def make_combo(self, parent, values):
        combo = ctk.CTkComboBox(parent, values=values, state="readonly", width=160)
        combo.set(values[0])
        combo.pack(side="left", padx=4)
        return combo

    def make_button(self, parent, text, command):
        ctk.CTkButton(parent, text=text, command=command).pack(side="left", padx=4)

    def make_table(self, parent, columns):
        frame = ctk.CTkFrame(parent)
        frame.pack(fill="both", expand=True, pady=4)
        table = ttk.Treeview(frame, columns=list(columns), show="headings", height=5)
        for key, (title, width) in columns.items():
            table.heading(key, text=title)
            table.column(key, width=width)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        table.pack(side="left", fill="both", expand=True)
        return table

    def fill_table(self, table, rows):
        table.delete(*table.get_children())
        for row in rows:
            table.insert("", "end", values=row)

    def make_property(self, row):
        data = dict(row)
        data["distance_to_center"] = PriceEstimator.calculate_distance(
            float(data["latitude"]), float(data["longitude"])
        )
        return create_property_from_row(data)

    def build_catalog(self, tab):
        top = self.make_row(tab)
        self.f_district = self.make_combo(top, ["Все"] + self.districts)
        self.f_type = self.make_combo(top, ["Все"] + self.types)
        self.f_price = self.make_entry(top, "Макс. цена, $")
        self.make_button(top, "Найти", self.load_catalog)

        self.catalog = self.make_table(tab, {
            "id": ("ID", 90), "name": ("Название", 380), "district": ("Округ", 120),
            "area": ("Район", 160), "type": ("Тип", 130), "price": ("Цена, $", 80),
            "nights": ("Мин. ночей", 90),
        })

        bottom = self.make_row(tab)
        self.b_guest = self.make_entry(bottom, "ID гостя")
        self.b_in = self.make_entry(bottom, "Заезд ДД.ММ.ГГГГ", 160)
        self.b_out = self.make_entry(bottom, "Выезд ДД.ММ.ГГГГ", 160)
        self.make_button(bottom, "Оценить цену", self.estimate)
        self.make_button(bottom, "Забронировать", self.book)

        self.result = ctk.CTkLabel(tab, text="Выберите объект в таблице", justify="left")
        self.result.pack(anchor="w", padx=8, pady=6)

    def load_catalog(self):
        text = self.f_price.get().strip()
        df = self.repo.search_listings(
            self.f_district.get(), self.f_type.get(),
            float(text) if text else None
        )
        items = [self.make_property(row) for row in df.to_dict("records")]
        items, _ = CatalogManager.insertion_sort(items)
        self.properties = {p.listing_id: p for p in items}
        self.fill_table(self.catalog, [
            (p.listing_id, p.name, p.district, p.neighborhood, p.room_type,
             p.base_price, p.minimum_nights)
            for p in items
        ])

    def selected_property(self):
        selected = self.catalog.selection()
        if not selected:
            raise ValueError("Сначала выберите объект в таблице")
        return self.properties[int(self.catalog.item(selected[0])["values"][0])]

    def estimate(self):
        prop = self.selected_property()
        price = self.estimator.predict_price(prop)
        info = self.estimator.explain_prediction(prop)
        top = sorted(info["contributions"].items(), key=lambda x: abs(x[1]), reverse=True)[:4]
        factors = ", ".join(f"{name}: {value:+.2f}$" for name, value in top)
        self.result.configure(text=(
            f"Оценка модели: {price}$ за ночь (в объявлении {prop.base_price}$)\n"
            f"Базовое значение: {info['base_price']}$. Главные факторы: {factors}"
        ))

    def book(self):
        prop = self.selected_property()
        guest_id = int(self.b_guest.get())
        check_in = datetime.strptime(self.b_in.get().strip(), "%d.%m.%Y").date()
        check_out = datetime.strptime(self.b_out.get().strip(), "%d.%m.%Y").date()
        if check_out <= check_in:
            raise ValueError("Дата выезда должна быть позже даты заезда")
        nights = (check_out - check_in).days
        if nights < prop.minimum_nights:
            raise ValueError(f"Минимальный срок проживания, ночей: {prop.minimum_nights}")
        total = prop.calculate_total_cost(nights)
        if not messagebox.askyesno("Бронирование", f"Ночей: {nights}, сумма: {total}$. Оформить?"):
            return
        self.repo.create_booking(prop.listing_id, guest_id, check_in, check_out, total)
        self.load_history()
        self.load_analytics()
        messagebox.showinfo("Готово", "Бронирование создано")

    def build_guests(self, tab):
        top = self.make_row(tab)
        self.g_search = self.make_entry(top, "Фамилия", 220)
        self.g_search.bind("<KeyRelease>", lambda event: self.load_guests())
        self.make_button(top, "Выбрать для брони", self.choose_guest)

        form = self.make_row(tab)
        self.g_name = self.make_entry(form, "Имя Фамилия", 220)
        self.g_email = self.make_entry(form, "Email", 220)
        self.g_phone = self.make_entry(form, "Телефон", 160)
        self.make_button(form, "Добавить гостя", self.add_guest)

        self.guests = self.make_table(tab, {
            "id": ("ID", 80), "name": ("Гость", 260),
            "email": ("Email", 260), "phone": ("Телефон", 200),
        })

    def load_guests(self):
        df = self.repo.find_guests(self.g_search.get().strip())
        self.fill_table(self.guests, df.values.tolist())

    def choose_guest(self):
        selected = self.guests.selection()
        if not selected:
            raise ValueError("Сначала выберите гостя в таблице")
        self.b_guest.delete(0, "end")
        self.b_guest.insert(0, self.guests.item(selected[0])["values"][0])
        self.tabs.set("Каталог и бронирование")

    def add_guest(self):
        name = self.g_name.get().strip()
        email = self.g_email.get().strip()
        if len(name.split()) < 2 or "@" not in email:
            raise ValueError("Укажите имя и фамилию через пробел и корректный email")
        guest_id = self.repo.add_guest(name, email, self.g_phone.get().strip())
        self.g_search.delete(0, "end")
        self.g_search.insert(0, name.split()[1])
        self.load_guests()
        messagebox.showinfo("Готово", f"Гость добавлен, ID {guest_id}")

    def build_crud(self, tab):
        first = self.make_row(tab)
        self.c_id = self.make_entry(first, "ID объекта")
        self.make_button(first, "Найти по ID", self.find_listing)

        second = self.make_row(tab)
        self.c_name = self.make_entry(second, "Название", 360)
        self.c_host = self.make_entry(second, "ID хозяина")
        self.c_district = self.make_combo(second, self.districts)
        self.c_area = self.make_entry(second, "Район", 180)

        third = self.make_row(tab)
        self.c_type = self.make_combo(third, self.types)
        self.c_price = self.make_entry(third, "Цена, $")
        self.c_nights = self.make_entry(third, "Мин. ночей")

        buttons = self.make_row(tab)
        self.make_button(buttons, "Добавить", self.add_listing)
        self.make_button(buttons, "Изменить цену", self.update_price)
        self.make_button(buttons, "Удалить", self.delete_listing)

        self.card = ctk.CTkLabel(tab, text="", justify="left")
        self.card.pack(anchor="w", padx=8, pady=10)

    def get_listing(self, listing_id):
        df = self.repo.search_listings(limit=1000000)
        found = df[df["listing_id"] == listing_id]
        if found.empty:
            raise ValueError("Объект с таким ID не найден")
        return found.iloc[0]

    def read_price(self):
        price = float(self.c_price.get())
        if price <= 0:
            raise ValueError("Цена должна быть больше нуля")
        return price

    def find_listing(self):
        row = self.get_listing(int(self.c_id.get()))
        self.card.configure(text=(
            f"{row['name']}\n{row['district']}, {row['neighborhood']}, {row['room_type']}\n"
            f"Цена: {row['price']}$, мин. ночей: {row['minimum_nights']}, хозяин: {row['host_name']}"
        ))

    def add_listing(self):
        name = self.c_name.get().strip()
        area = self.c_area.get().strip()
        if not name or not area:
            raise ValueError("Заполните название и район")
        self.repo.add_listing(
            int(self.c_id.get()), name, int(self.c_host.get()), self.c_district.get(),
            area, self.c_type.get(), self.read_price(), int(self.c_nights.get())
        )
        self.refresh_after_change("Объект добавлен")

    def update_price(self):
        listing_id = int(self.c_id.get())
        self.get_listing(listing_id)
        self.repo.update_listing_price(listing_id, self.read_price())
        self.refresh_after_change("Цена изменена")

    def delete_listing(self):
        listing_id = int(self.c_id.get())
        row = self.get_listing(listing_id)
        question = f"Удалить «{row['name']}» вместе с его бронированиями и их историей?"
        if not messagebox.askyesno("Удаление", question):
            return
        self.repo.delete_listing(listing_id)
        self.card.configure(text="")
        self.refresh_after_change("Объект удален")

    def refresh_after_change(self, message):
        self.load_catalog()
        self.load_history()
        self.load_analytics()
        messagebox.showinfo("Готово", message)

    def build_history(self, tab):
        top = self.make_row(tab)
        self.h_status = self.make_combo(top, ["Pending", "Confirmed", "Completed", "Cancelled"])
        self.make_button(top, "Изменить статус", self.change_status)
        self.make_button(top, "Обновить", self.load_history)
        self.history = self.make_table(tab, {
            "id": ("№", 70), "booking": ("Бронь", 70), "listing": ("Объект", 280),
            "guest": ("Гость", 160), "old": ("Был", 90), "new": ("Стал", 90),
            "date": ("Когда", 150), "comment": ("Комментарий", 250),
        })

    def load_history(self):
        df = self.repo.get_booking_history()
        df["changed_at"] = df["changed_at"].dt.strftime("%d.%m.%Y %H:%M:%S")
        df["old_status"] = df["old_status"].fillna("—")
        self.fill_table(self.history, df.values.tolist())

    def change_status(self):
        selected = self.history.selection()
        if not selected:
            raise ValueError("Выберите запись нужного бронирования")
        booking_id = int(self.history.item(selected[0])["values"][1])
        self.repo.update_booking_status(booking_id, self.h_status.get())
        self.load_history()
        self.load_analytics()

    def build_analytics(self, tab):
        top = self.make_row(tab)
        self.make_button(top, "Обновить отчет", self.load_analytics)
        self.kpi = self.make_table(tab, {
            "district": ("Округ", 160), "listings": ("Объектов", 90),
            "bookings": ("Броней", 90), "revenue": ("Выручка, $", 130),
            "adr": ("ADR, $", 90), "revpar": ("RevPAR, $", 100),
            "share": ("Доля, %", 90),
        })
        self.figure = Figure(figsize=(11, 3.5), layout="constrained")
        self.canvas = FigureCanvasTkAgg(self.figure, master=tab)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

    def load_analytics(self):
        kpi = self.repo.get_district_kpi()
        monthly = self.repo.get_monthly_dynamics()
        self.fill_table(self.kpi, kpi.values.tolist())
        self.figure.clear()
        adr, share, dynamics = self.figure.subplots(1, 3)
        adr.bar(kpi["district"], kpi["adr"].astype(float))
        adr.set_title("ADR по округам, $")
        share.bar(kpi["district"], kpi["revenue_share_pct"].astype(float), color="tab:orange")
        share.set_title("Доля выручки, %")
        months = [d.strftime("%m.%y") for d in monthly["booking_month"]]
        dynamics.plot(months, monthly["monthly_revenue"].astype(float), marker="o")
        dynamics.set_title("По месяцам, $")
        for axis in (adr, share, dynamics):
            axis.title.set_fontsize(11)
        for axis in (adr, share):
            axis.tick_params(axis="x", labelrotation=30, labelsize=8)
        dynamics.tick_params(axis="x", labelrotation=60, labelsize=8)
        self.canvas.draw()


if __name__ == "__main__":
    ctk.set_appearance_mode("light")
    app = DesktopApp()
    app.mainloop()
