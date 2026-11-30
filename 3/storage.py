"""Модуль сохранения и загрузки автомобилей и заказов в CSV-файлы."""

from __future__ import annotations

import csv
import os
from typing import Iterable

from models import Car, Order, create_default_cars

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CARS_FILE = os.path.join(BASE_DIR, "cars.csv")
DEFAULT_ORDERS_FILE = os.path.join(BASE_DIR, "orders.csv")

CAR_FIELDS = [
    "car_id",
    "brand",
    "model",
    "plate",
    "year",
    "color",
    "car_class",
    "transmission",
    "price_per_day",
    "status",
]

ORDER_FIELDS = [
    "order_id",
    "client_name",
    "iin",
    "phone",
    "license_number",
    "age",
    "experience",
    "car_id",
    "car_display",
    "plate",
    "car_brand",
    "car_class",
    "price_per_day",
    "start_date",
    "end_date",
    "actual_return_date",
    "days",
    "services",
    "base_cost",
    "services_cost",
    "discount_percent",
    "discount_amount",
    "overdue_days",
    "penalty_amount",
    "total_cost",
    "status",
]


class StorageError(RuntimeError):
    """Ошибка чтения или записи CSV-файла."""


def _atomic_write_csv(filepath: str, fieldnames: list[str], rows: Iterable[dict[str, object]]) -> None:
    """Безопасно записывает CSV через временный файл, чтобы не повредить существующие данные."""
    directory = os.path.dirname(os.path.abspath(filepath))
    temp_path = f"{filepath}.tmp"
    try:
        if directory:
            os.makedirs(directory, exist_ok=True)
        with open(temp_path, mode="w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
        os.replace(temp_path, filepath)
    except (OSError, csv.Error) as exc:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        raise StorageError(f"Не удалось сохранить файл '{os.path.basename(filepath)}': {exc}") from exc


def load_cars(filepath: str = DEFAULT_CARS_FILE) -> list[Car]:
    """Загружает каталог автомобилей из CSV. При отсутствии файла создаёт начальный каталог."""
    if not os.path.exists(filepath):
        cars = create_default_cars()
        save_cars(cars, filepath)
        return cars

    try:
        with open(filepath, mode="r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if not reader.fieldnames or not set(CAR_FIELDS).issubset(set(reader.fieldnames)):
                raise StorageError(
                    f"Файл '{os.path.basename(filepath)}' имеет некорректную структуру столбцов."
                )
            cars: list[Car] = []
            for row in reader:
                cars.append(
                    Car(
                        car_id=row["car_id"].strip(),
                        brand=row["brand"].strip(),
                        model=row["model"].strip(),
                        plate=row["plate"].strip(),
                        year=int(row["year"]),
                        color=row["color"].strip(),
                        car_class=row["car_class"].strip(),
                        transmission=row["transmission"].strip(),
                        price_per_day=float(row["price_per_day"]),
                        status=row["status"].strip(),
                    )
                )
            return cars
    except StorageError:
        raise
    except (OSError, csv.Error, ValueError, KeyError) as exc:
        raise StorageError(f"Не удалось загрузить файл '{os.path.basename(filepath)}': {exc}") from exc


def save_cars(cars: list[Car], filepath: str = DEFAULT_CARS_FILE) -> None:
    """Сохраняет каталог автомобилей в CSV."""
    rows = [
        {
            "car_id": car.car_id,
            "brand": car.brand,
            "model": car.model,
            "plate": car.plate,
            "year": car.year,
            "color": car.color,
            "car_class": car.car_class,
            "transmission": car.transmission,
            "price_per_day": car.price_per_day,
            "status": car.status,
        }
        for car in cars
    ]
    _atomic_write_csv(filepath, CAR_FIELDS, rows)


def load_orders(filepath: str = DEFAULT_ORDERS_FILE) -> list[Order]:
    """Загружает заказы из CSV. При отсутствии файла создаёт пустой файл с заголовками."""
    if not os.path.exists(filepath):
        save_orders([], filepath)
        return []

    try:
        with open(filepath, mode="r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if not reader.fieldnames or not set(ORDER_FIELDS).issubset(set(reader.fieldnames)):
                raise StorageError(
                    f"Файл '{os.path.basename(filepath)}' имеет некорректную структуру столбцов."
                )
            orders: list[Order] = []
            for row in reader:
                raw_services = row.get("services", "").strip()
                services = [s.strip() for s in raw_services.split(";") if s.strip()] if raw_services else []
                orders.append(
                    Order(
                        order_id=row["order_id"].strip(),
                        client_name=row["client_name"].strip(),
                        iin=row["iin"].strip(),
                        phone=row["phone"].strip(),
                        license_number=row["license_number"].strip(),
                        age=int(row["age"]),
                        experience=int(row["experience"]),
                        car_id=row["car_id"].strip(),
                        car_display=row["car_display"].strip(),
                        plate=row["plate"].strip(),
                        car_brand=row["car_brand"].strip(),
                        car_class=row["car_class"].strip(),
                        price_per_day=float(row["price_per_day"]),
                        start_date=row["start_date"].strip(),
                        end_date=row["end_date"].strip(),
                        actual_return_date=row.get("actual_return_date", "").strip(),
                        days=int(row["days"]),
                        services=services,
                        base_cost=float(row["base_cost"]),
                        services_cost=float(row["services_cost"]),
                        discount_percent=int(row["discount_percent"]),
                        discount_amount=float(row["discount_amount"]),
                        overdue_days=int(row["overdue_days"]),
                        penalty_amount=float(row["penalty_amount"]),
                        total_cost=float(row["total_cost"]),
                        status=row["status"].strip(),
                    )
                )
            return orders
    except StorageError:
        raise
    except (OSError, csv.Error, ValueError, KeyError) as exc:
        raise StorageError(f"Не удалось загрузить файл '{os.path.basename(filepath)}': {exc}") from exc


def save_orders(orders: list[Order], filepath: str = DEFAULT_ORDERS_FILE) -> None:
    """Сохраняет список заказов в CSV."""
    rows = [
        {
            "order_id": order.order_id,
            "client_name": order.client_name,
            "iin": order.iin,
            "phone": order.phone,
            "license_number": order.license_number,
            "age": order.age,
            "experience": order.experience,
            "car_id": order.car_id,
            "car_display": order.car_display,
            "plate": order.plate,
            "car_brand": order.car_brand,
            "car_class": order.car_class,
            "price_per_day": order.price_per_day,
            "start_date": order.start_date,
            "end_date": order.end_date,
            "actual_return_date": order.actual_return_date,
            "days": order.days,
            "services": "; ".join(order.services),
            "base_cost": order.base_cost,
            "services_cost": order.services_cost,
            "discount_percent": order.discount_percent,
            "discount_amount": order.discount_amount,
            "overdue_days": order.overdue_days,
            "penalty_amount": order.penalty_amount,
            "total_cost": order.total_cost,
            "status": order.status,
        }
        for order in orders
    ]
    _atomic_write_csv(filepath, ORDER_FIELDS, rows)
