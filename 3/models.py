"""Модели данных, константы, валидация и расчёты для приложения проката автомобилей."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Iterable

DATE_FORMAT = "%Y-%m-%d"

CAR_CLASSES = ("Эконом", "Комфорт", "Бизнес", "Внедорожник")
TRANSMISSIONS = ("Автомат", "Механика")

CAR_STATUS_FREE = "Свободен"
CAR_STATUS_RENTED = "Арендован"

ORDER_STATUS_ACTIVE = "Активен"
ORDER_STATUS_COMPLETED = "Завершён"
ORDER_STATUS_CANCELLED = "Отменён"

EXTRA_SERVICES: dict[str, int] = {
    "Детское кресло": 3000,
    "Навигатор": 2000,
    "Дополнительный водитель": 5000,
    "Расширенная страховка": 8000,
    "Доставка автомобиля по адресу": 4000,
}


@dataclass
class Car:
    """Автомобиль в каталоге проката."""

    car_id: str
    brand: str
    model: str
    plate: str
    year: int
    color: str
    car_class: str
    transmission: str
    price_per_day: float
    status: str = CAR_STATUS_FREE

    @property
    def display_name(self) -> str:
        """Краткое отображаемое название автомобиля."""
        return f"{self.brand} {self.model}"


@dataclass
class Order:
    """Заказ на аренду автомобиля."""

    order_id: str
    client_name: str
    iin: str
    phone: str
    license_number: str
    age: int
    experience: int
    car_id: str
    car_display: str
    plate: str
    car_brand: str
    car_class: str
    price_per_day: float
    start_date: str
    end_date: str
    actual_return_date: str = ""
    days: int = 1
    services: list[str] = field(default_factory=list)
    base_cost: float = 0.0
    services_cost: float = 0.0
    discount_percent: int = 0
    discount_amount: float = 0.0
    overdue_days: int = 0
    penalty_amount: float = 0.0
    total_cost: float = 0.0
    status: str = ORDER_STATUS_ACTIVE


def create_default_cars() -> list[Car]:
    """Создаёт начальный каталог из 12 автомобилей."""
    return [
        Car("CAR-01", "Hyundai", "Solaris", "101ABC01", 2022, "Белый", "Эконом", "Автомат", 14000, CAR_STATUS_FREE),
        Car("CAR-02", "Kia", "Rio", "202DEF02", 2021, "Серебристый", "Эконом", "Механика", 12000, CAR_STATUS_FREE),
        Car("CAR-03", "Chevrolet", "Cobalt", "303GHI01", 2023, "Синий", "Эконом", "Автомат", 13000, CAR_STATUS_FREE),
        Car("CAR-04", "Renault", "Logan", "404JKL05", 2020, "Серый", "Эконом", "Механика", 11000, CAR_STATUS_FREE),
        Car("CAR-05", "Toyota", "Corolla", "505MNO01", 2022, "Чёрный", "Комфорт", "Автомат", 19000, CAR_STATUS_FREE),
        Car("CAR-06", "Hyundai", "Elantra", "606PQR02", 2023, "Белый", "Комфорт", "Автомат", 20000, CAR_STATUS_FREE),
        Car("CAR-07", "Skoda", "Octavia", "707STU01", 2021, "Синий", "Комфорт", "Механика", 18000, CAR_STATUS_FREE),
        Car("CAR-08", "Toyota", "Camry", "808VWX01", 2023, "Чёрный", "Бизнес", "Автомат", 30000, CAR_STATUS_FREE),
        Car("CAR-09", "BMW", "5 Series", "909YZA02", 2022, "Тёмно-синий", "Бизнес", "Автомат", 45000, CAR_STATUS_FREE),
        Car("CAR-10", "Mercedes-Benz", "E-Class", "111BCD01", 2023, "Серебристый", "Бизнес", "Автомат", 48000, CAR_STATUS_FREE),
        Car("CAR-11", "Toyota", "Land Cruiser Prado", "222EFG01", 2022, "Чёрный", "Внедорожник", "Автомат", 52000, CAR_STATUS_FREE),
        Car("CAR-12", "Hyundai", "Tucson", "333HIJ02", 2023, "Зелёный", "Внедорожник", "Автомат", 28000, CAR_STATUS_FREE),
    ]


class ValidationError(ValueError):
    """Ошибка проверки введённых пользователем данных."""


def parse_date(date_str: str) -> date:
    """Разбирает строку даты в формате ГГГГ-ММ-ДД."""
    cleaned = date_str.strip()
    if not cleaned:
        raise ValidationError("Не указана дата. Используйте формат ГГГГ-ММ-ДД.")
    try:
        return datetime.strptime(cleaned, DATE_FORMAT).date()
    except ValueError as exc:
        raise ValidationError(
            f"Некорректный формат даты '{cleaned}'. Ожидается ГГГГ-ММ-ДД (например, {date.today().strftime(DATE_FORMAT)})."
        ) from exc


def calculate_rental_days(
    start_str: str,
    end_str: str,
    *,
    allow_past_start: bool = False,
    today: date | None = None,
) -> tuple[date, date, int]:
    """Проверяет даты аренды и возвращает (дата_начала, дата_возврата, дней)."""
    current_day = today or date.today()
    start_dt = parse_date(start_str)
    end_dt = parse_date(end_str)

    if not allow_past_start and start_dt < current_day:
        raise ValidationError("Дата начала аренды не может быть в прошлом.")
    if end_dt <= start_dt:
        raise ValidationError("Дата возврата должна быть позже даты начала аренды.")

    days = (end_dt - start_dt).days
    return start_dt, end_dt, days


def get_discount_percent(days: int) -> int:
    """Возвращает размер скидки в процентах в зависимости от срока аренды."""
    if days >= 30:
        return 15
    if days >= 14:
        return 10
    if days >= 7:
        return 5
    return 0


def calculate_price(days: int, price_per_day: float, selected_services: Iterable[str]) -> dict[str, float | int]:
    """Рассчитывает основную стоимость, услуги, скидку и итоговую сумму."""
    if days < 1:
        raise ValidationError("Количество дней аренды должно быть не менее 1.")

    base_cost = round(days * float(price_per_day), 2)
    services_cost = round(sum(EXTRA_SERVICES[s] for s in selected_services if s in EXTRA_SERVICES), 2)
    discount_percent = get_discount_percent(days)
    subtotal = base_cost + services_cost
    discount_amount = round(subtotal * (discount_percent / 100.0), 2)
    total_cost = round(subtotal - discount_amount, 2)

    return {
        "base_cost": base_cost,
        "services_cost": services_cost,
        "discount_percent": discount_percent,
        "discount_amount": discount_amount,
        "total_cost": total_cost,
    }


def calculate_overdue_penalty(
    planned_end_str: str,
    actual_return_str: str,
    price_per_day: float,
) -> tuple[int, float]:
    """Вычисляет количество дней просрочки и штраф (150% суточной стоимости за день)."""
    planned_dt = parse_date(planned_end_str)
    actual_dt = parse_date(actual_return_str)
    overdue_days = max(0, (actual_dt - planned_dt).days)
    penalty = round(overdue_days * float(price_per_day) * 1.5, 2)
    return overdue_days, penalty


def validate_client_data(
    full_name: str,
    iin: str,
    phone: str,
    license_number: str,
    age_str: str,
    experience_str: str,
) -> tuple[int, int]:
    """Проверяет корректность данных клиента и возвращает (возраст, стаж)."""
    if not full_name.strip():
        raise ValidationError("Укажите Ф. И. О. клиента.")

    clean_iin = iin.strip()
    if not clean_iin:
        raise ValidationError("Укажите ИИН клиента.")
    if not (clean_iin.isdigit() and len(clean_iin) == 12):
        raise ValidationError("ИИН должен содержать ровно 12 цифр.")

    if not phone.strip():
        raise ValidationError("Укажите номер телефона клиента.")

    if not license_number.strip():
        raise ValidationError("Укажите номер водительского удостоверения.")

    try:
        age = int(age_str.strip())
    except ValueError as exc:
        raise ValidationError("Возраст должен быть целым числом.") from exc

    if age < 21:
        raise ValidationError("Клиент должен быть не младше 21 года.")

    try:
        experience = int(experience_str.strip())
    except ValueError as exc:
        raise ValidationError("Водительский стаж должен быть целым числом.") from exc

    if experience < 2:
        raise ValidationError("Водительский стаж должен быть не менее 2 лет.")
    if experience >= age:
        raise ValidationError("Водительский стаж не может быть больше или равен возрасту клиента.")

    return age, experience


def format_money(amount: float) -> str:
    """Форматирует денежную сумму для отображения."""
    if float(amount).is_integer():
        return f"{int(amount):,}".replace(",", " ")
    return f"{amount:,.2f}".replace(",", " ")
