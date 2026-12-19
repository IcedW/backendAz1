from decimal import Decimal

from django.core.management.base import BaseCommand

from products.models import Product

SEED = [
    ("Механическая клавиатура KeyPro", "KB-1042", "Компактная 75% клавиатура с тактильными переключателями и горячей заменой свичей.", "electronics", "8990.00", 14, True),
    ("Беспроводная мышь AirClick", "MS-2088", "Лёгкий корпус 58 г, сенсор 26 000 DPI, зарядка через USB-C.", "electronics", "4590.00", 27, True),
    ("Худи из плотного хлопка", "CL-3011", "Свободный крой oversize, плотность 420 г/м², мягкий начёс внутри.", "clothing", "3890.00", 8, True),
    ("Электрический чайник Kettle One", "HM-4105", "Объём 1.5 л, точный выбор температуры от 40°C до 100°C, корпус из стали.", "home", "5490.00", 0, False),
    ("Чистая архитектура (Р. Мартин)", "BK-5001", "Практическое руководство по проектированию масштабируемых программных систем.", "books", "1290.00", 35, True),
    ("Коврик для йоги GripMax", "SP-6024", "Толщина 6 мм, нескользящее покрытие, ремень для переноски в комплекте.", "sports", "2190.00", 19, True),
    ('Монитор 27" IPS QHD', "MN-7700", "Разрешение 2560×1440, частота 165 Гц, охват 99% sRGB.", "electronics", "26990.00", 5, True),
    ("Термокружка Steel 450 мл", "HM-4190", "Держит тепло до 6 часов, герметичная крышка с кнопкой.", "home", "1690.00", 42, True),
]


class Command(BaseCommand):
    help = "Заполняет БД тестовыми товарами (как в mock-режиме фронтенда)."

    def handle(self, *args, **options):
        created = 0
        for name, sku, desc, cat, price, stock, avail in SEED:
            _, was_created = Product.objects.get_or_create(
                sku=sku,
                defaults=dict(
                    name=name,
                    description=desc,
                    category=cat,
                    price=Decimal(price),
                    stock=stock,
                    is_available=avail,
                ),
            )
            created += was_created
        self.stdout.write(self.style.SUCCESS(f"Добавлено товаров: {created}"))
