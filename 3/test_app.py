"""Автоматические тесты для бизнес-логики, CSV-хранилища и GUI приложения «Прокат автомобилей»."""

from __future__ import annotations

from datetime import date, timedelta
import os
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from main import CarRentalApp
from models import (
    CAR_STATUS_FREE,
    CAR_STATUS_RENTED,
    DATE_FORMAT,
    ORDER_STATUS_ACTIVE,
    ORDER_STATUS_CANCELLED,
    ORDER_STATUS_COMPLETED,
    ValidationError,
    calculate_overdue_penalty,
    calculate_price,
    calculate_rental_days,
    create_default_cars,
    get_discount_percent,
    validate_client_data,
)
from storage import StorageError, load_cars, load_orders, save_cars, save_orders


class TestModelsAndCalculations(unittest.TestCase):
    """Тесты валидации, скидок, стоимости и просрочки."""

    def test_default_cars_count_and_fields(self) -> None:
        cars = create_default_cars()
        self.assertGreaterEqual(len(cars), 10)
        self.assertTrue(all(c.status == CAR_STATUS_FREE for c in cars))

    def test_validate_client_data_valid(self) -> None:
        age, exp = validate_client_data(
            "Иванов Иван Иванович",
            "990101300123",
            "+77001234567",
            "AB123456",
            "25",
            "4",
        )
        self.assertEqual((age, exp), (25, 4))

    def test_validate_client_data_errors(self) -> None:
        with self.assertRaises(ValidationError):
            validate_client_data("", "990101300123", "123", "AB1", "25", "4")
        with self.assertRaises(ValidationError):
            validate_client_data("Тест", "12345", "123", "AB1", "25", "4")
        with self.assertRaises(ValidationError):
            validate_client_data("Тест", "99010130012a", "123", "AB1", "25", "4")
        with self.assertRaises(ValidationError):
            validate_client_data("Тест", "990101300123", "123", "AB1", "20", "2")
        with self.assertRaises(ValidationError):
            validate_client_data("Тест", "990101300123", "123", "AB1", "25", "1")

    def test_rental_days_validation(self) -> None:
        today = date(2026, 11, 30)
        start, end, days = calculate_rental_days("2026-11-30", "2026-12-05", today=today)
        self.assertEqual((start, end, days), (date(2026, 11, 30), date(2026, 12, 5), 5))

        with self.assertRaises(ValidationError):
            calculate_rental_days("2026-11-29", "2026-12-01", today=today)
        with self.assertRaises(ValidationError):
            calculate_rental_days("2026-12-01", "2026-12-01", today=today)
        with self.assertRaises(ValidationError):
            calculate_rental_days("30-11-2026", "2026-12-05", today=today)

    def test_discounts_and_price(self) -> None:
        self.assertEqual(get_discount_percent(6), 0)
        self.assertEqual(get_discount_percent(7), 5)
        self.assertEqual(get_discount_percent(14), 10)
        self.assertEqual(get_discount_percent(30), 15)

        res = calculate_price(10, 10000, ["Детское кресло", "Навигатор"])
        self.assertEqual(res["base_cost"], 100000.0)
        self.assertEqual(res["services_cost"], 5000.0)
        self.assertEqual(res["discount_percent"], 5)
        self.assertEqual(res["discount_amount"], 5250.0)
        self.assertEqual(res["total_cost"], 99750.0)

    def test_overdue_penalty(self) -> None:
        overdue_days, penalty = calculate_overdue_penalty("2026-12-05", "2026-12-07", 20000)
        self.assertEqual(overdue_days, 2)
        self.assertEqual(penalty, 60000.0)

        no_overdue, zero_penalty = calculate_overdue_penalty("2026-12-05", "2026-12-04", 20000)
        self.assertEqual((no_overdue, zero_penalty), (0, 0.0))


class TestStorage(unittest.TestCase):
    """Тесты сохранения и загрузки CSV."""

    def test_save_and_load_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cars_path = os.path.join(tmp, "cars.csv")
            orders_path = os.path.join(tmp, "orders.csv")

            cars = load_cars(cars_path)
            self.assertEqual(len(cars), 12)
            cars[0].status = CAR_STATUS_RENTED
            save_cars(cars, cars_path)

            reloaded_cars = load_cars(cars_path)
            self.assertEqual(reloaded_cars[0].status, CAR_STATUS_RENTED)

            orders = load_orders(orders_path)
            self.assertEqual(orders, [])

    def test_corrupted_csv_raises_storage_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_path = os.path.join(tmp, "bad_cars.csv")
            with open(bad_path, "w", encoding="utf-8") as f:
                f.write("wrong,columns\n1,2\n")
            with self.assertRaises(StorageError):
                load_cars(bad_path)


class TestCarRentalGUI(unittest.TestCase):
    """Интеграционные тесты Tkinter-приложения."""

    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.cars_path = os.path.join(self.tmp_dir.name, "cars.csv")
        self.orders_path = os.path.join(self.tmp_dir.name, "orders.csv")
        self.root = tk.Tk()
        self.root.withdraw()
        self.app = CarRentalApp(self.root, cars_file=self.cars_path, orders_file=self.orders_path)
        self.root.update()

    def tearDown(self) -> None:
        self.root.destroy()
        self.tmp_dir.cleanup()

    def test_combobox_brand_updates_models(self) -> None:
        self.app.var_pick_brand.set("Toyota")
        self.app._on_brand_selected()
        models = list(self.app.cb_pick_model["values"])
        self.assertIn("Camry", models)
        self.assertIn("Corolla", models)
        self.assertNotIn("Solaris", models)

    def test_create_order_cancel_and_delete(self) -> None:
        today = date.today()
        end = today + timedelta(days=7)

        car_id = self.app.cars[0].car_id
        self.app.cars_tree.selection_set(car_id)
        self.app._on_car_table_select()

        self.app.var_client_name.set("Ахметов Серик")
        self.app.var_iin.set("950505300111")
        self.app.var_phone.set("+77015554433")
        self.app.var_license.set("KZ998877")
        self.app.var_age.set("30")
        self.app.var_experience.set("8")
        self.app.var_start_date.set(today.strftime(DATE_FORMAT))
        self.app.var_end_date.set(end.strftime(DATE_FORMAT))
        self.app.service_vars["Навигатор"].set(True)
        self.app._recalculate_cost()

        with patch("main.messagebox.showinfo"):
            self.app.create_rental_order()

        self.assertEqual(len(self.app.orders), 1)
        order = self.app.orders[0]
        self.assertEqual(order.status, ORDER_STATUS_ACTIVE)
        self.assertEqual(self.app.cars[0].status, CAR_STATUS_RENTED)
        self.assertEqual(self.app.var_client_name.get(), "")

        # Проверка поиска и фильтрации
        self.app.var_search_query.set("Ахметов")
        self.app._apply_filters()
        self.assertEqual(len(self.app.orders_tree.get_children()), 1)

        self.app.var_search_query.set("Несуществующий")
        self.app._apply_filters()
        self.assertEqual(len(self.app.orders_tree.get_children()), 0)

        self.app.reset_all_filters()
        self.assertEqual(len(self.app.orders_tree.get_children()), 1)

        # Отмена аренды
        self.app.orders_tree.selection_set(order.order_id)
        with patch("main.messagebox.askyesno", return_value=True), patch("main.messagebox.showinfo"):
            self.app.cancel_selected_order()

        self.assertEqual(self.app.orders[0].status, ORDER_STATUS_CANCELLED)
        self.assertEqual(self.app.cars[0].status, CAR_STATUS_FREE)

        # Удаление записи
        self.app.orders_tree.selection_set(order.order_id)
        with patch("main.messagebox.askyesno", return_value=True), patch("main.messagebox.showinfo"):
            self.app.delete_selected_order()

        self.assertEqual(len(self.app.orders), 0)

    def test_persistence_across_restart(self) -> None:
        car_id = self.app.cars[1].car_id
        self.app.cars_tree.selection_set(car_id)
        self.app._on_car_table_select()
        self.app.var_client_name.set("Петрова Анна")
        self.app.var_iin.set("980202400222")
        self.app.var_phone.set("+77021112233")
        self.app.var_license.set("KZ112233")
        self.app.var_age.set("28")
        self.app.var_experience.set("5")

        with patch("main.messagebox.showinfo"):
            self.app.create_rental_order()

        reloaded_orders = load_orders(self.orders_path)
        reloaded_cars = load_cars(self.cars_path)
        self.assertEqual(len(reloaded_orders), 1)
        self.assertEqual(reloaded_orders[0].client_name, "Петрова Анна")
        self.assertEqual(reloaded_cars[1].status, CAR_STATUS_RENTED)


if __name__ == "__main__":
    unittest.main()
