"""Графическое приложение «Прокат автомобилей» на библиотеке Tkinter."""

from __future__ import annotations

from datetime import date, timedelta
import tkinter as tk
from tkinter import messagebox, ttk
import uuid

from models import (
    CAR_CLASSES,
    CAR_STATUS_FREE,
    CAR_STATUS_RENTED,
    DATE_FORMAT,
    EXTRA_SERVICES,
    ORDER_STATUS_ACTIVE,
    ORDER_STATUS_CANCELLED,
    ORDER_STATUS_COMPLETED,
    TRANSMISSIONS,
    Car,
    Order,
    ValidationError,
    calculate_overdue_penalty,
    calculate_price,
    calculate_rental_days,
    format_money,
    parse_date,
    validate_client_data,
)
from storage import (
    DEFAULT_CARS_FILE,
    DEFAULT_ORDERS_FILE,
    StorageError,
    load_cars,
    load_orders,
    save_cars,
    save_orders,
)


class CarRentalApp:
    """Главное приложение для управления прокатом автомобилей."""

    def __init__(
        self,
        root: tk.Tk,
        cars_file: str = DEFAULT_CARS_FILE,
        orders_file: str = DEFAULT_ORDERS_FILE,
    ) -> None:
        self.root = root
        self.cars_file = cars_file
        self.orders_file = orders_file

        self.root.title("Прокат автомобилей")
        self.root.geometry("1260x840")
        self.root.minsize(920, 640)

        self._configure_style()

        self.cars: list[Car] = []
        self.orders: list[Order] = []
        self.selected_car_id: str | None = None
        self._storage_blocked = False

        self._load_initial_data()
        self._init_variables()
        self._build_ui()
        self._refresh_brand_models()
        self._refresh_cars_table()
        self._refresh_orders_table()
        self._recalculate_cost()

    def _configure_style(self) -> None:
        """Настраивает оформление виджетов ttk."""
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Title.TLabelframe.Label", font=("Segoe UI", 10, "bold"))
        style.configure("Total.TLabel", font=("Segoe UI", 11, "bold"), foreground="#0b5394")
        style.configure("Accent.TButton", font=("Segoe UI", 9, "bold"))

    def _load_initial_data(self) -> None:
        """Загружает автомобили и заказы из CSV-файлов при запуске."""
        try:
            self.cars = load_cars(self.cars_file)
        except StorageError as exc:
            self._storage_blocked = True
            messagebox.showerror("Ошибка загрузки автомобилей", str(exc), parent=self.root)
            self.cars = []

        try:
            self.orders = load_orders(self.orders_file)
        except StorageError as exc:
            self._storage_blocked = True
            messagebox.showerror("Ошибка загрузки заказов", str(exc), parent=self.root)
            self.orders = []

    def _save_all(self) -> bool:
        """Сохраняет автомобили и заказы в CSV-файлы."""
        if self._storage_blocked:
            messagebox.showerror(
                "Сохранение заблокировано",
                "При запуске произошла ошибка чтения CSV-файлов. Исправьте файлы вручную, чтобы не потерять прежние записи.",
                parent=self.root,
            )
            return False
        try:
            save_cars(self.cars, self.cars_file)
            save_orders(self.orders, self.orders_file)
            return True
        except StorageError as exc:
            messagebox.showerror("Ошибка сохранения данных", str(exc), parent=self.root)
            return False

    def _init_variables(self) -> None:
        """Инициализирует переменные формы и фильтров."""
        today = date.today()
        tomorrow = today + timedelta(days=1)

        # Поля клиента
        self.var_client_name = tk.StringVar()
        self.var_iin = tk.StringVar()
        self.var_phone = tk.StringVar()
        self.var_license = tk.StringVar()
        self.var_age = tk.StringVar()
        self.var_experience = tk.StringVar()

        # Поля выбора автомобиля (связанные Combobox)
        self.var_pick_brand = tk.StringVar(value="Все")
        self.var_pick_model = tk.StringVar(value="Все")
        self.var_pick_class = tk.StringVar(value="Все")
        self.var_pick_transmission = tk.StringVar(value="Все")
        self.var_selected_car_text = tk.StringVar(value="Автомобиль не выбран (выберите строку в каталоге)")

        # Срок аренды
        self.var_start_date = tk.StringVar(value=today.strftime(DATE_FORMAT))
        self.var_end_date = tk.StringVar(value=tomorrow.strftime(DATE_FORMAT))
        self.var_days_info = tk.StringVar(value="1 дн.")

        # Дополнительные услуги
        self.service_vars: dict[str, tk.BooleanVar] = {
            name: tk.BooleanVar(value=False) for name in EXTRA_SERVICES
        }

        # Расчёт стоимости
        self.var_base_cost = tk.StringVar(value="0 тг")
        self.var_services_cost = tk.StringVar(value="0 тг")
        self.var_discount_info = tk.StringVar(value="0% (0 тг)")
        self.var_total_cost = tk.StringVar(value="0 тг")

        # Поиск и фильтрация
        self.var_search_query = tk.StringVar()
        self.var_filter_brand = tk.StringVar(value="Все")
        self.var_filter_class = tk.StringVar(value="Все")
        self.var_filter_status = tk.StringVar(value="Все")

    def _build_ui(self) -> None:
        """Собирает все блоки графического интерфейса."""
        container = ttk.Frame(self.root, padding=8)
        container.pack(fill="both", expand=True)

        container.columnconfigure(0, weight=1)
        container.rowconfigure(0, weight=0)
        container.rowconfigure(1, weight=1)
        container.rowconfigure(2, weight=1)

        # Верхний блок: Клиент + Срок, услуги и расчёт
        top_frame = ttk.Frame(container)
        top_frame.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        top_frame.columnconfigure(0, weight=1)
        top_frame.columnconfigure(1, weight=2)

        self._build_client_frame(top_frame)
        self._build_rental_calc_frame(top_frame)

        # Средний блок: Выбор автомобиля и каталог
        self._build_cars_frame(container)

        # Нижний блок: Поиск, фильтрация, заказы и управление
        self._build_orders_frame(container)

    def _build_client_frame(self, parent: ttk.Frame) -> None:
        """Создаёт форму регистрации клиента."""
        frame = ttk.LabelFrame(parent, text="Данные клиента", padding=8, style="Title.TLabelframe")
        frame.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        frame.columnconfigure(1, weight=1)

        fields = [
            ("Ф. И. О. клиента *:", self.var_client_name),
            ("ИИН (12 цифр) *:", self.var_iin),
            ("Телефон *:", self.var_phone),
            ("Вод. удостоверение *:", self.var_license),
            ("Возраст (от 21) *:", self.var_age),
            ("Стаж (от 2 лет) *:", self.var_experience),
        ]

        for row_idx, (label_text, var) in enumerate(fields):
            ttk.Label(frame, text=label_text).grid(row=row_idx, column=0, sticky="w", pady=3, padx=(0, 8))
            entry = ttk.Entry(frame, textvariable=var)
            entry.grid(row=row_idx, column=1, sticky="ew", pady=3)

        ttk.Label(
            frame,
            text="* Обязательные поля для оформления аренды",
            foreground="#555555",
            font=("Segoe UI", 8),
        ).grid(row=len(fields), column=0, columnspan=2, sticky="w", pady=(6, 0))

    def _build_rental_calc_frame(self, parent: ttk.Frame) -> None:
        """Создаёт область срока аренды, дополнительных услуг и расчёта стоимости."""
        frame = ttk.LabelFrame(
            parent,
            text="Срок аренды, дополнительные услуги и расчёт стоимости",
            padding=8,
            style="Title.TLabelframe",
        )
        frame.grid(row=0, column=1, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)

        # Левая подколонка: Даты и доп. услуги
        left_sub = ttk.Frame(frame)
        left_sub.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        left_sub.columnconfigure(1, weight=1)

        ttk.Label(left_sub, text="Дата начала (ГГГГ-ММ-ДД):").grid(row=0, column=0, sticky="w", pady=2)
        start_entry = ttk.Entry(left_sub, textvariable=self.var_start_date, width=14)
        start_entry.grid(row=0, column=1, sticky="w", pady=2, padx=(6, 0))
        start_entry.bind("<KeyRelease>", lambda _e: self._recalculate_cost())
        start_entry.bind("<FocusOut>", lambda _e: self._recalculate_cost())

        ttk.Label(left_sub, text="Дата возврата (ГГГГ-ММ-ДД):").grid(row=1, column=0, sticky="w", pady=2)
        end_entry = ttk.Entry(left_sub, textvariable=self.var_end_date, width=14)
        end_entry.grid(row=1, column=1, sticky="w", pady=2, padx=(6, 0))
        end_entry.bind("<KeyRelease>", lambda _e: self._recalculate_cost())
        end_entry.bind("<FocusOut>", lambda _e: self._recalculate_cost())

        ttk.Label(left_sub, text="Количество дней:").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Label(left_sub, textvariable=self.var_days_info, font=("Segoe UI", 9, "bold")).grid(
            row=2, column=1, sticky="w", pady=2, padx=(6, 0)
        )

        services_box = ttk.LabelFrame(left_sub, text="Дополнительные услуги", padding=6)
        services_box.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        for idx, (srv_name, srv_price) in enumerate(EXTRA_SERVICES.items()):
            cb = ttk.Checkbutton(
                services_box,
                text=f"{srv_name} ({format_money(srv_price)} тг)",
                variable=self.service_vars[srv_name],
                command=self._recalculate_cost,
            )
            cb.grid(row=idx, column=0, sticky="w", pady=1)

        # Правая подколонка: выбранный авто + расчёт + кнопки
        right_sub = ttk.Frame(frame)
        right_sub.grid(row=0, column=1, sticky="nsew")
        right_sub.columnconfigure(1, weight=1)

        ttk.Label(right_sub, text="Выбранный авто:", font=("Segoe UI", 9, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w"
        )
        ttk.Label(
            right_sub,
            textvariable=self.var_selected_car_text,
            foreground="#1b4f72",
            wraplength=280,
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 8))

        calc_box = ttk.LabelFrame(right_sub, text="Расчёт стоимости", padding=6)
        calc_box.grid(row=2, column=0, columnspan=2, sticky="ew")
        calc_box.columnconfigure(1, weight=1)

        ttk.Label(calc_box, text="Основная стоимость:").grid(row=0, column=0, sticky="w", pady=2)
        ttk.Label(calc_box, textvariable=self.var_base_cost).grid(row=0, column=1, sticky="e", pady=2)

        ttk.Label(calc_box, text="Доп. услуги:").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Label(calc_box, textvariable=self.var_services_cost).grid(row=1, column=1, sticky="e", pady=2)

        ttk.Label(calc_box, text="Скидка (7/14/30 дн.):").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Label(calc_box, textvariable=self.var_discount_info).grid(row=2, column=1, sticky="e", pady=2)

        ttk.Separator(calc_box, orient="horizontal").grid(row=3, column=0, columnspan=2, sticky="ew", pady=4)

        ttk.Label(calc_box, text="Итоговая сумма:", font=("Segoe UI", 10, "bold")).grid(row=4, column=0, sticky="w", pady=2)
        ttk.Label(calc_box, textvariable=self.var_total_cost, style="Total.TLabel").grid(row=4, column=1, sticky="e", pady=2)

        btn_row = ttk.Frame(right_sub)
        btn_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        btn_row.columnconfigure(0, weight=1)
        btn_row.columnconfigure(1, weight=1)

        ttk.Button(
            btn_row,
            text="Оформить аренду",
            style="Accent.TButton",
            command=self.create_rental_order,
        ).grid(row=0, column=0, sticky="ew", padx=(0, 4))

        ttk.Button(
            btn_row,
            text="Очистить форму",
            command=self.clear_form,
        ).grid(row=0, column=1, sticky="ew", padx=(4, 0))

    def _build_cars_frame(self, parent: ttk.Frame) -> None:
        """Создаёт блок выбора автомобиля (Combobox) и таблицу каталога (Treeview)."""
        frame = ttk.LabelFrame(
            parent,
            text="Выбор и каталог автомобилей",
            padding=8,
            style="Title.TLabelframe",
        )
        frame.grid(row=1, column=0, sticky="nsew", pady=(0, 6))
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)

        # Панель связанных списков Combobox
        pick_bar = ttk.Frame(frame)
        pick_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        brands = ["Все"] + sorted({c.brand for c in self.cars})
        classes = ["Все", *CAR_CLASSES]
        transmissions = ["Все", *TRANSMISSIONS]

        ttk.Label(pick_bar, text="Марка:").pack(side="left", padx=(0, 4))
        self.cb_pick_brand = ttk.Combobox(
            pick_bar, textvariable=self.var_pick_brand, values=brands, state="readonly", width=15
        )
        self.cb_pick_brand.pack(side="left", padx=(0, 10))
        self.cb_pick_brand.bind("<<ComboboxSelected>>", self._on_brand_selected)

        ttk.Label(pick_bar, text="Модель:").pack(side="left", padx=(0, 4))
        self.cb_pick_model = ttk.Combobox(
            pick_bar, textvariable=self.var_pick_model, values=["Все"], state="readonly", width=18
        )
        self.cb_pick_model.pack(side="left", padx=(0, 10))
        self.cb_pick_model.bind("<<ComboboxSelected>>", lambda _e: self._refresh_cars_table())

        ttk.Label(pick_bar, text="Класс:").pack(side="left", padx=(0, 4))
        self.cb_pick_class = ttk.Combobox(
            pick_bar, textvariable=self.var_pick_class, values=classes, state="readonly", width=13
        )
        self.cb_pick_class.pack(side="left", padx=(0, 10))
        self.cb_pick_class.bind("<<ComboboxSelected>>", lambda _e: self._refresh_cars_table())

        ttk.Label(pick_bar, text="КПП:").pack(side="left", padx=(0, 4))
        self.cb_pick_transmission = ttk.Combobox(
            pick_bar, textvariable=self.var_pick_transmission, values=transmissions, state="readonly", width=11
        )
        self.cb_pick_transmission.pack(side="left", padx=(0, 10))
        self.cb_pick_transmission.bind("<<ComboboxSelected>>", lambda _e: self._refresh_cars_table())

        ttk.Button(pick_bar, text="Сбросить выбор авто", command=self._reset_car_pickers).pack(side="left")

        # Таблица каталога автомобилей
        tree_frame = ttk.Frame(frame)
        tree_frame.grid(row=1, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        columns = ("brand", "model", "plate", "year", "color", "car_class", "transmission", "price", "status")
        self.cars_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=6, selectmode="browse")

        headings = {
            "brand": ("Марка", 120),
            "model": ("Модель", 150),
            "plate": ("Госномер", 105),
            "year": ("Год", 70),
            "color": ("Цвет", 110),
            "car_class": ("Класс", 110),
            "transmission": ("КПП", 100),
            "price": ("Цена/сут (тг)", 115),
            "status": ("Статус", 110),
        }
        for col, (title, width) in headings.items():
            anchor = "center" if col in ("plate", "year", "price", "status") else "w"
            self.cars_tree.heading(col, text=title)
            self.cars_tree.column(col, width=width, minwidth=65, anchor=anchor)

        self.cars_tree.tag_configure("free", background="#f3fbf3")
        self.cars_tree.tag_configure("rented", background="#fceeee", foreground="#7b241c")

        y_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.cars_tree.yview)
        x_scroll = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.cars_tree.xview)
        self.cars_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.cars_tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.cars_tree.bind("<<TreeviewSelect>>", self._on_car_table_select)

    def _build_orders_frame(self, parent: ttk.Frame) -> None:
        """Создаёт панель поиска/фильтрации, кнопки управления и таблицу заказов."""
        frame = ttk.LabelFrame(
            parent,
            text="Заказы, поиск и фильтрация",
            padding=8,
            style="Title.TLabelframe",
        )
        frame.grid(row=2, column=0, sticky="nsew")
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)

        # Строка поиска и фильтрации
        filter_bar = ttk.Frame(frame)
        filter_bar.grid(row=0, column=0, sticky="ew", pady=(0, 6))

        ttk.Label(filter_bar, text="Поиск (Ф. И. О. / Госномер):").pack(side="left", padx=(0, 4))
        search_entry = ttk.Entry(filter_bar, textvariable=self.var_search_query, width=24)
        search_entry.pack(side="left", padx=(0, 10))
        search_entry.bind("<KeyRelease>", lambda _e: self._apply_filters())

        brands = ["Все"] + sorted({c.brand for c in self.cars})
        classes = ["Все", *CAR_CLASSES]
        statuses = [
            "Все",
            CAR_STATUS_FREE,
            CAR_STATUS_RENTED,
            ORDER_STATUS_ACTIVE,
            ORDER_STATUS_COMPLETED,
            ORDER_STATUS_CANCELLED,
        ]

        ttk.Label(filter_bar, text="Марка:").pack(side="left", padx=(0, 4))
        cb_f_brand = ttk.Combobox(
            filter_bar, textvariable=self.var_filter_brand, values=brands, state="readonly", width=13
        )
        cb_f_brand.pack(side="left", padx=(0, 8))
        cb_f_brand.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())

        ttk.Label(filter_bar, text="Класс:").pack(side="left", padx=(0, 4))
        cb_f_class = ttk.Combobox(
            filter_bar, textvariable=self.var_filter_class, values=classes, state="readonly", width=12
        )
        cb_f_class.pack(side="left", padx=(0, 8))
        cb_f_class.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())

        ttk.Label(filter_bar, text="Статус:").pack(side="left", padx=(0, 4))
        cb_f_status = ttk.Combobox(
            filter_bar, textvariable=self.var_filter_status, values=statuses, state="readonly", width=12
        )
        cb_f_status.pack(side="left", padx=(0, 10))
        cb_f_status.bind("<<ComboboxSelected>>", lambda _e: self._apply_filters())

        ttk.Button(filter_bar, text="Показать все", command=self.reset_all_filters).pack(side="left")

        # Панель действий над заказами
        actions_bar = ttk.Frame(frame)
        actions_bar.grid(row=1, column=0, sticky="ew", pady=(0, 6))

        ttk.Button(actions_bar, text="Оформить возврат", command=self.open_return_dialog).pack(side="left", padx=(0, 6))
        ttk.Button(actions_bar, text="Изменить заказ", command=self.open_edit_order_dialog).pack(side="left", padx=(0, 6))
        ttk.Button(actions_bar, text="Отменить аренду", command=self.cancel_selected_order).pack(side="left", padx=(0, 6))
        ttk.Button(actions_bar, text="Удалить запись", command=self.delete_selected_order).pack(side="left", padx=(0, 6))
        ttk.Button(actions_bar, text="Подробнее", command=self.open_order_details_dialog).pack(side="left")

        # Таблица заказов
        tree_frame = ttk.Frame(frame)
        tree_frame.grid(row=2, column=0, sticky="nsew")
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(0, weight=1)

        columns = ("client", "car", "plate", "start_date", "end_date", "days", "total", "status")
        self.orders_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", height=7, selectmode="browse")

        headings = {
            "client": ("Клиент", 210),
            "car": ("Автомобиль", 190),
            "plate": ("Госномер", 105),
            "start_date": ("Дата начала", 110),
            "end_date": ("Дата возврата", 110),
            "days": ("Дней", 65),
            "total": ("Сумма (тг)", 120),
            "status": ("Статус", 110),
        }
        for col, (title, width) in headings.items():
            anchor = "center" if col in ("plate", "start_date", "end_date", "days", "total", "status") else "w"
            self.orders_tree.heading(col, text=title)
            self.orders_tree.column(col, width=width, minwidth=60, anchor=anchor)

        self.orders_tree.tag_configure(ORDER_STATUS_ACTIVE, background="#eef5ff")
        self.orders_tree.tag_configure(ORDER_STATUS_COMPLETED, background="#f3fbf3")
        self.orders_tree.tag_configure(ORDER_STATUS_CANCELLED, background="#f5f5f5", foreground="#777777")

        y_scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.orders_tree.yview)
        x_scroll = ttk.Scrollbar(tree_frame, orient="horizontal", command=self.orders_tree.xview)
        self.orders_tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.orders_tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.orders_tree.bind("<Double-1>", lambda _e: self.open_order_details_dialog())

    def _on_brand_selected(self, _event: tk.Event | None = None) -> None:
        """Обновляет список моделей при выборе марки и обновляет таблицу каталога."""
        self._refresh_brand_models()
        self._refresh_cars_table()

    def _refresh_brand_models(self) -> None:
        """Заполняет Combobox моделей в соответствии с выбранной маркой."""
        brand = self.var_pick_brand.get()
        if brand == "Все":
            models = sorted({c.model for c in self.cars})
        else:
            models = sorted({c.model for c in self.cars if c.brand == brand})

        values = ["Все", *models]
        self.cb_pick_model["values"] = values
        if self.var_pick_model.get() not in values:
            self.var_pick_model.set("Все")

    def _reset_car_pickers(self) -> None:
        """Сбрасывает фильтры выбора автомобиля."""
        self.var_pick_brand.set("Все")
        self._refresh_brand_models()
        self.var_pick_model.set("Все")
        self.var_pick_class.set("Все")
        self.var_pick_transmission.set("Все")
        self._refresh_cars_table()

    def _apply_filters(self) -> None:
        """Применяет поисковый запрос и фильтры к каталогу и заказам."""
        self._refresh_cars_table()
        self._refresh_orders_table()

    def reset_all_filters(self) -> None:
        """Сбрасывает все фильтры и поисковую строку (кнопка «Показать все»)."""
        self.var_search_query.set("")
        self.var_filter_brand.set("Все")
        self.var_filter_class.set("Все")
        self.var_filter_status.set("Все")
        self._reset_car_pickers()
        self._refresh_orders_table()

    def _get_car_by_id(self, car_id: str | None) -> Car | None:
        """Находит автомобиль по его идентификатору."""
        if not car_id:
            return None
        return next((c for c in self.cars if c.car_id == car_id), None)

    def _get_order_by_id(self, order_id: str | None) -> Order | None:
        """Находит заказ по его идентификатору."""
        if not order_id:
            return None
        return next((o for o in self.orders if o.order_id == order_id), None)

    def _refresh_cars_table(self) -> None:
        """Обновляет содержимое Treeview каталога автомобилей с учётом фильтров."""
        for item in self.cars_tree.get_children():
            self.cars_tree.delete(item)

        pick_brand = self.var_pick_brand.get()
        pick_model = self.var_pick_model.get()
        pick_class = self.var_pick_class.get()
        pick_trans = self.var_pick_transmission.get()

        query = self.var_search_query.get().strip().lower()
        flt_brand = self.var_filter_brand.get()
        flt_class = self.var_filter_class.get()
        flt_status = self.var_filter_status.get()

        for car in self.cars:
            if pick_brand != "Все" and car.brand != pick_brand:
                continue
            if pick_model != "Все" and car.model != pick_model:
                continue
            if pick_class != "Все" and car.car_class != pick_class:
                continue
            if pick_trans != "Все" and car.transmission != pick_trans:
                continue

            if query and query not in car.plate.lower() and query not in car.display_name.lower():
                continue
            if flt_brand != "Все" and car.brand != flt_brand:
                continue
            if flt_class != "Все" and car.car_class != flt_class:
                continue
            if flt_status in (CAR_STATUS_FREE, CAR_STATUS_RENTED) and car.status != flt_status:
                continue

            tag = "free" if car.status == CAR_STATUS_FREE else "rented"
            self.cars_tree.insert(
                "",
                "end",
                iid=car.car_id,
                values=(
                    car.brand,
                    car.model,
                    car.plate,
                    car.year,
                    car.color,
                    car.car_class,
                    car.transmission,
                    format_money(car.price_per_day),
                    car.status,
                ),
                tags=(tag,),
            )

        if self.selected_car_id and self.cars_tree.exists(self.selected_car_id):
            self.cars_tree.selection_set(self.selected_car_id)

    def _refresh_orders_table(self) -> None:
        """Обновляет содержимое Treeview заказов с учётом поиска и фильтров."""
        for item in self.orders_tree.get_children():
            self.orders_tree.delete(item)

        query = self.var_search_query.get().strip().lower()
        flt_brand = self.var_filter_brand.get()
        flt_class = self.var_filter_class.get()
        flt_status = self.var_filter_status.get()

        for order in self.orders:
            if query:
                if query not in order.client_name.lower() and query not in order.plate.lower():
                    continue
            if flt_brand != "Все" and order.car_brand != flt_brand:
                continue
            if flt_class != "Все" and order.car_class != flt_class:
                continue
            if flt_status in (ORDER_STATUS_ACTIVE, ORDER_STATUS_COMPLETED, ORDER_STATUS_CANCELLED):
                if order.status != flt_status:
                    continue

            self.orders_tree.insert(
                "",
                "end",
                iid=order.order_id,
                values=(
                    order.client_name,
                    order.car_display,
                    order.plate,
                    order.start_date,
                    order.end_date,
                    order.days,
                    format_money(order.total_cost),
                    order.status,
                ),
                tags=(order.status,),
            )

    def _on_car_table_select(self, _event: tk.Event | None = None) -> None:
        """Обрабатывает выбор автомобиля в таблице каталога."""
        selection = self.cars_tree.selection()
        if not selection:
            return
        car = self._get_car_by_id(selection[0])
        if not car:
            return
        self.selected_car_id = car.car_id
        self.var_selected_car_text.set(
            f"{car.brand} {car.model} ({car.plate}), {car.car_class}, {car.transmission} — "
            f"{format_money(car.price_per_day)} тг/сут [{car.status}]"
        )
        self._recalculate_cost()

    def _get_selected_services(self) -> list[str]:
        """Возвращает список отмеченных дополнительных услуг."""
        return [name for name, var in self.service_vars.items() if var.get()]

    def _recalculate_cost(self) -> None:
        """Автоматически вычисляет количество дней и итоговую стоимость аренды."""
        try:
            _start, _end, days = calculate_rental_days(
                self.var_start_date.get(),
                self.var_end_date.get(),
            )
            self.var_days_info.set(f"{days} дн.")
        except ValidationError:
            self.var_days_info.set("Ошибка дат")
            self.var_base_cost.set("0 тг")
            self.var_services_cost.set("0 тг")
            self.var_discount_info.set("0% (0 тг)")
            self.var_total_cost.set("0 тг")
            return

        car = self._get_car_by_id(self.selected_car_id)
        price_per_day = car.price_per_day if car else 0.0
        selected_services = self._get_selected_services()
        calc = calculate_price(days, price_per_day, selected_services)

        self.var_base_cost.set(f"{format_money(calc['base_cost'])} тг")
        self.var_services_cost.set(f"{format_money(calc['services_cost'])} тг")
        self.var_discount_info.set(
            f"{calc['discount_percent']}% (-{format_money(calc['discount_amount'])} тг)"
        )
        self.var_total_cost.set(f"{format_money(calc['total_cost'])} тг")

    def clear_form(self) -> None:
        """Очищает форму клиента, выбранные услуги, выбор авто и сбрасывает даты."""
        today = date.today()
        tomorrow = today + timedelta(days=1)

        self.var_client_name.set("")
        self.var_iin.set("")
        self.var_phone.set("")
        self.var_license.set("")
        self.var_age.set("")
        self.var_experience.set("")

        self.var_start_date.set(today.strftime(DATE_FORMAT))
        self.var_end_date.set(tomorrow.strftime(DATE_FORMAT))

        for var in self.service_vars.values():
            var.set(False)

        self.selected_car_id = None
        self.var_selected_car_text.set("Автомобиль не выбран (выберите строку в каталоге)")
        if self.cars_tree.selection():
            self.cars_tree.selection_remove(*self.cars_tree.selection())

        self._recalculate_cost()

    def create_rental_order(self) -> None:
        """Проверяет форму, рассчитывает стоимость и оформляет новый заказ аренды."""
        try:
            age, experience = validate_client_data(
                self.var_client_name.get(),
                self.var_iin.get(),
                self.var_phone.get(),
                self.var_license.get(),
                self.var_age.get(),
                self.var_experience.get(),
            )
            start_dt, end_dt, days = calculate_rental_days(
                self.var_start_date.get(),
                self.var_end_date.get(),
            )
        except ValidationError as exc:
            messagebox.showerror("Ошибка проверки данных", str(exc), parent=self.root)
            return

        car = self._get_car_by_id(self.selected_car_id)
        if not car:
            messagebox.showerror(
                "Ошибка выбора автомобиля",
                "Выберите свободный автомобиль из таблицы каталога.",
                parent=self.root,
            )
            return
        if car.status != CAR_STATUS_FREE:
            messagebox.showerror(
                "Автомобиль недоступен",
                f"Автомобиль {car.display_name} ({car.plate}) сейчас имеет статус '{car.status}'. Выберите свободный автомобиль.",
                parent=self.root,
            )
            return

        selected_services = self._get_selected_services()
        calc = calculate_price(days, car.price_per_day, selected_services)

        order = Order(
            order_id=f"ORD-{uuid.uuid4().hex[:8].upper()}",
            client_name=self.var_client_name.get().strip(),
            iin=self.var_iin.get().strip(),
            phone=self.var_phone.get().strip(),
            license_number=self.var_license.get().strip(),
            age=age,
            experience=experience,
            car_id=car.car_id,
            car_display=car.display_name,
            plate=car.plate,
            car_brand=car.brand,
            car_class=car.car_class,
            price_per_day=car.price_per_day,
            start_date=start_dt.strftime(DATE_FORMAT),
            end_date=end_dt.strftime(DATE_FORMAT),
            actual_return_date="",
            days=days,
            services=selected_services,
            base_cost=float(calc["base_cost"]),
            services_cost=float(calc["services_cost"]),
            discount_percent=int(calc["discount_percent"]),
            discount_amount=float(calc["discount_amount"]),
            overdue_days=0,
            penalty_amount=0.0,
            total_cost=float(calc["total_cost"]),
            status=ORDER_STATUS_ACTIVE,
        )

        prev_status = car.status
        car.status = CAR_STATUS_RENTED
        self.orders.append(order)

        if not self._save_all():
            car.status = prev_status
            self.orders.pop()
            return

        self._refresh_cars_table()
        self._refresh_orders_table()
        messagebox.showinfo(
            "Аренда оформлена",
            f"Заказ {order.order_id} успешно оформлен!\n"
            f"Автомобиль: {car.display_name} ({car.plate})\n"
            f"Итоговая сумма: {format_money(order.total_cost)} тг",
            parent=self.root,
        )
        self.clear_form()

    def _get_selected_order(self) -> Order | None:
        """Возвращает выбранный в таблице заказ или показывает предупреждение."""
        selection = self.orders_tree.selection()
        if not selection:
            messagebox.showwarning("Заказ не выбран", "Выберите заказ в таблице заказов.", parent=self.root)
            return None
        order = self._get_order_by_id(selection[0])
        if not order:
            messagebox.showerror("Ошибка", "Выбранный заказ не найден.", parent=self.root)
            return None
        return order

    def open_return_dialog(self) -> None:
        """Открывает окно оформления возврата автомобиля с расчётом просрочки."""
        order = self._get_selected_order()
        if not order:
            return
        if order.status != ORDER_STATUS_ACTIVE:
            messagebox.showerror(
                "Возврат невозможен",
                f"Повторное оформление возврата запрещено: заказ уже имеет статус '{order.status}'.",
                parent=self.root,
            )
            return

        win = tk.Toplevel(self.root)
        win.title(f"Оформление возврата — {order.order_id}")
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        frame = ttk.Frame(win, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        var_actual_date = tk.StringVar(value=date.today().strftime(DATE_FORMAT))
        var_preview = tk.StringVar()

        ttk.Label(frame, text="Клиент:").grid(row=0, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(frame, text=order.client_name, font=("Segoe UI", 9, "bold")).grid(row=0, column=1, sticky="w", pady=3)

        ttk.Label(frame, text="Автомобиль:").grid(row=1, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(frame, text=f"{order.car_display} ({order.plate})").grid(row=1, column=1, sticky="w", pady=3)

        ttk.Label(frame, text="Дата начала / план возврата:").grid(row=2, column=0, sticky="w", pady=3, padx=(0, 8))
        ttk.Label(frame, text=f"{order.start_date} — {order.end_date}").grid(row=2, column=1, sticky="w", pady=3)

        ttk.Label(frame, text="Фактическая дата возврата:").grid(row=3, column=0, sticky="w", pady=3, padx=(0, 8))
        entry_actual = ttk.Entry(frame, textvariable=var_actual_date, width=16)
        entry_actual.grid(row=3, column=1, sticky="w", pady=3)

        lbl_preview = ttk.Label(frame, textvariable=var_preview, foreground="#1b4f72", wraplength=340)
        lbl_preview.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 10))

        def update_preview(*_args: object) -> None:
            try:
                actual_dt = parse_date(var_actual_date.get())
                start_dt = parse_date(order.start_date)
                if actual_dt < start_dt:
                    var_preview.set("Ошибка: фактическая дата возврата раньше даты начала аренды.")
                    return
                overdue_days, penalty = calculate_overdue_penalty(
                    order.end_date,
                    var_actual_date.get(),
                    order.price_per_day,
                )
                new_total = round(order.total_cost + penalty, 2)
                if overdue_days > 0:
                    var_preview.set(
                        f"Просрочка: {overdue_days} дн.\n"
                        f"Штраф (150%/сут): {format_money(penalty)} тг\n"
                        f"Итоговая сумма с учётом штрафа: {format_money(new_total)} тг"
                    )
                else:
                    var_preview.set(
                        f"Просрочки нет (0 дн.). Штраф: 0 тг.\n"
                        f"Итоговая сумма: {format_money(new_total)} тг"
                    )
            except ValidationError as exc:
                var_preview.set(str(exc))

        entry_actual.bind("<KeyRelease>", update_preview)
        update_preview()

        def confirm_return() -> None:
            try:
                actual_dt = parse_date(var_actual_date.get())
                start_dt = parse_date(order.start_date)
            except ValidationError as exc:
                messagebox.showerror("Ошибка даты", str(exc), parent=win)
                return

            if actual_dt < start_dt:
                messagebox.showerror(
                    "Ошибка даты",
                    "Дата фактического возврата не может быть раньше даты начала аренды.",
                    parent=win,
                )
                return

            overdue_days, penalty = calculate_overdue_penalty(
                order.end_date,
                actual_dt.strftime(DATE_FORMAT),
                order.price_per_day,
            )

            if overdue_days > 0:
                messagebox.showwarning(
                    "Зафиксирована просрочка аренды",
                    f"Просрочка составила {overdue_days} дн.\n"
                    f"Начислен штраф (150% суточной стоимости в день): {format_money(penalty)} тг.\n"
                    f"Новая итоговая сумма: {format_money(order.total_cost + penalty)} тг.",
                    parent=win,
                )

            order.actual_return_date = actual_dt.strftime(DATE_FORMAT)
            order.overdue_days = overdue_days
            order.penalty_amount = penalty
            order.total_cost = round(order.total_cost + penalty, 2)
            order.status = ORDER_STATUS_COMPLETED

            car = self._get_car_by_id(order.car_id)
            if car:
                car.status = CAR_STATUS_FREE

            if not self._save_all():
                return

            self._refresh_cars_table()
            self._refresh_orders_table()
            win.destroy()
            messagebox.showinfo(
                "Возврат оформлен",
                f"Автомобиль {order.car_display} ({order.plate}) возвращён и снова свободен.\n"
                f"Статус заказа: {order.status}.",
                parent=self.root,
            )

        btns = ttk.Frame(frame)
        btns.grid(row=5, column=0, columnspan=2, sticky="e")
        ttk.Button(btns, text="Подтвердить возврат", style="Accent.TButton", command=confirm_return).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(btns, text="Отмена", command=win.destroy).pack(side="left")

    def open_edit_order_dialog(self) -> None:
        """Открывает окно Toplevel для изменения активного заказа."""
        order = self._get_selected_order()
        if not order:
            return
        if order.status != ORDER_STATUS_ACTIVE:
            messagebox.showwarning(
                "Редактирование недоступно",
                f"Изменение разрешено только для активных заказов (текущий статус: '{order.status}').",
                parent=self.root,
            )
            return

        win = tk.Toplevel(self.root)
        win.title(f"Изменение заказа — {order.order_id}")
        win.transient(self.root)
        win.grab_set()
        win.resizable(False, False)

        frame = ttk.Frame(win, padding=12)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        var_name = tk.StringVar(value=order.client_name)
        var_iin = tk.StringVar(value=order.iin)
        var_phone = tk.StringVar(value=order.phone)
        var_license = tk.StringVar(value=order.license_number)
        var_age = tk.StringVar(value=str(order.age))
        var_exp = tk.StringVar(value=str(order.experience))
        var_start = tk.StringVar(value=order.start_date)
        var_end = tk.StringVar(value=order.end_date)
        var_summary = tk.StringVar()

        srv_vars = {name: tk.BooleanVar(value=(name in order.services)) for name in EXTRA_SERVICES}

        entries = [
            ("Ф. И. О. клиента:", var_name),
            ("ИИН (12 цифр):", var_iin),
            ("Телефон:", var_phone),
            ("Вод. удостоверение:", var_license),
            ("Возраст:", var_age),
            ("Стаж:", var_exp),
            ("Дата начала (ГГГГ-ММ-ДД):", var_start),
            ("Дата возврата (ГГГГ-ММ-ДД):", var_end),
        ]

        for idx, (lbl, var) in enumerate(entries):
            ttk.Label(frame, text=lbl).grid(row=idx, column=0, sticky="w", pady=3, padx=(0, 8))
            ent = ttk.Entry(frame, textvariable=var, width=28)
            ent.grid(row=idx, column=1, sticky="ew", pady=3)
            if lbl.startswith("Дата"):
                ent.bind("<KeyRelease>", lambda _e: update_calc())

        srv_frame = ttk.LabelFrame(frame, text="Дополнительные услуги", padding=6)
        srv_frame.grid(row=len(entries), column=0, columnspan=2, sticky="ew", pady=(8, 6))

        def update_calc() -> None:
            try:
                _s, _e, days = calculate_rental_days(
                    var_start.get(), var_end.get(), allow_past_start=True
                )
                chosen = [name for name, v in srv_vars.items() if v.get()]
                calc = calculate_price(days, order.price_per_day, chosen)
                var_summary.set(
                    f"Срок: {days} дн. | База: {format_money(calc['base_cost'])} тг | "
                    f"Услуги: {format_money(calc['services_cost'])} тг | "
                    f"Скидка: {calc['discount_percent']}% | "
                    f"Итого: {format_money(calc['total_cost'])} тг"
                )
            except ValidationError as exc:
                var_summary.set(str(exc))

        for idx, (srv_name, srv_price) in enumerate(EXTRA_SERVICES.items()):
            ttk.Checkbutton(
                srv_frame,
                text=f"{srv_name} ({format_money(srv_price)} тг)",
                variable=srv_vars[srv_name],
                command=update_calc,
            ).grid(row=idx, column=0, sticky="w", pady=1)

        ttk.Label(frame, textvariable=var_summary, foreground="#0b5394", wraplength=380).grid(
            row=len(entries) + 1, column=0, columnspan=2, sticky="w", pady=(4, 10)
        )
        update_calc()

        def save_changes() -> None:
            try:
                age, exp = validate_client_data(
                    var_name.get(),
                    var_iin.get(),
                    var_phone.get(),
                    var_license.get(),
                    var_age.get(),
                    var_exp.get(),
                )
                start_dt, end_dt, days = calculate_rental_days(
                    var_start.get(),
                    var_end.get(),
                    allow_past_start=True,
                )
            except ValidationError as exc:
                messagebox.showerror("Ошибка проверки данных", str(exc), parent=win)
                return

            chosen = [name for name, v in srv_vars.items() if v.get()]
            calc = calculate_price(days, order.price_per_day, chosen)

            order.client_name = var_name.get().strip()
            order.iin = var_iin.get().strip()
            order.phone = var_phone.get().strip()
            order.license_number = var_license.get().strip()
            order.age = age
            order.experience = exp
            order.start_date = start_dt.strftime(DATE_FORMAT)
            order.end_date = end_dt.strftime(DATE_FORMAT)
            order.days = days
            order.services = chosen
            order.base_cost = float(calc["base_cost"])
            order.services_cost = float(calc["services_cost"])
            order.discount_percent = int(calc["discount_percent"])
            order.discount_amount = float(calc["discount_amount"])
            order.total_cost = float(calc["total_cost"])

            if not self._save_all():
                return

            self._refresh_orders_table()
            win.destroy()
            messagebox.showinfo("Заказ обновлён", f"Изменения в заказе {order.order_id} сохранены.", parent=self.root)

        btns = ttk.Frame(frame)
        btns.grid(row=len(entries) + 2, column=0, columnspan=2, sticky="e")
        ttk.Button(btns, text="Сохранить изменения", style="Accent.TButton", command=save_changes).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(btns, text="Отмена", command=win.destroy).pack(side="left")

    def cancel_selected_order(self) -> None:
        """Отменяет активную аренду и возвращает автомобилю статус Свободен."""
        order = self._get_selected_order()
        if not order:
            return
        if order.status != ORDER_STATUS_ACTIVE:
            messagebox.showwarning(
                "Отмена невозможна",
                f"Нельзя отменить заказ со статусом '{order.status}'.",
                parent=self.root,
            )
            return

        if not messagebox.askyesno(
            "Подтверждение отмены",
            f"Вы действительно хотите отменить аренду {order.order_id} ({order.car_display}, {order.plate})?",
            parent=self.root,
        ):
            return

        order.status = ORDER_STATUS_CANCELLED
        car = self._get_car_by_id(order.car_id)
        if car:
            car.status = CAR_STATUS_FREE

        if not self._save_all():
            return

        self._refresh_cars_table()
        self._refresh_orders_table()
        messagebox.showinfo("Аренда отменена", f"Заказ {order.order_id} отменён.", parent=self.root)

    def delete_selected_order(self) -> None:
        """Удаляет выбранный заказ после подтверждения пользователя."""
        order = self._get_selected_order()
        if not order:
            return

        if not messagebox.askyesno(
            "Подтверждение удаления",
            f"Удалить запись заказа {order.order_id} ({order.client_name}, {order.car_display})?",
            parent=self.root,
        ):
            return

        if order.status == ORDER_STATUS_ACTIVE:
            car = self._get_car_by_id(order.car_id)
            if car:
                car.status = CAR_STATUS_FREE

        self.orders = [o for o in self.orders if o.order_id != order.order_id]

        if not self._save_all():
            return

        self._refresh_cars_table()
        self._refresh_orders_table()
        messagebox.showinfo("Запись удалена", f"Заказ {order.order_id} удалён.", parent=self.root)

    def open_order_details_dialog(self) -> None:
        """Открывает окно Toplevel с подробной информацией о заказе."""
        order = self._get_selected_order()
        if not order:
            return

        win = tk.Toplevel(self.root)
        win.title(f"Подробности заказа — {order.order_id}")
        win.transient(self.root)
        win.resizable(False, False)

        frame = ttk.Frame(win, padding=14)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(1, weight=1)

        services_text = ", ".join(order.services) if order.services else "Нет"
        actual_ret = order.actual_return_date if order.actual_return_date else "Ещё не возвращён"

        rows = [
            ("Номер заказа:", order.order_id),
            ("Статус заказа:", order.status),
            ("Клиент:", order.client_name),
            ("ИИН:", order.iin),
            ("Телефон:", order.phone),
            ("Вод. удостоверение:", order.license_number),
            ("Возраст / стаж:", f"{order.age} лет / {order.experience} лет"),
            ("Автомобиль:", f"{order.car_display} ({order.car_class})"),
            ("Госномер:", order.plate),
            ("Цена за сутки:", f"{format_money(order.price_per_day)} тг"),
            ("Срок по договору:", f"{order.start_date} — {order.end_date} ({order.days} дн.)"),
            ("Факт. дата возврата:", actual_ret),
            ("Доп. услуги:", services_text),
            ("Основная стоимость:", f"{format_money(order.base_cost)} тг"),
            ("Стоимость услуг:", f"{format_money(order.services_cost)} тг"),
            ("Скидка:", f"{order.discount_percent}% (-{format_money(order.discount_amount)} тг)"),
            ("Просрочка / штраф:", f"{order.overdue_days} дн. / {format_money(order.penalty_amount)} тг"),
            ("Итоговая сумма:", f"{format_money(order.total_cost)} тг"),
        ]

        for idx, (label_text, value_text) in enumerate(rows):
            ttk.Label(frame, text=label_text, font=("Segoe UI", 9, "bold")).grid(
                row=idx, column=0, sticky="nw", pady=2, padx=(0, 12)
            )
            ttk.Label(frame, text=value_text, wraplength=320).grid(row=idx, column=1, sticky="w", pady=2)

        ttk.Button(frame, text="Закрыть", command=win.destroy).grid(
            row=len(rows), column=0, columnspan=2, sticky="e", pady=(10, 0)
        )


def main() -> None:
    """Точка входа в приложение."""
    root = tk.Tk()
    CarRentalApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
