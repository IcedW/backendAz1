from django.db import models


class Product(models.Model):
    class Category(models.TextChoices):
        ELECTRONICS = "electronics", "Электроника"
        CLOTHING = "clothing", "Одежда"
        HOME = "home", "Дом и кухня"
        BOOKS = "books", "Книги"
        SPORTS = "sports", "Спорт"

    name = models.CharField(max_length=255)
    sku = models.CharField(max_length=64, unique=True)
    description = models.TextField(blank=True, default="")
    # имя blob-а загруженной картинки в Azure Storage (пусто — без картинки)
    image = models.CharField(max_length=255, blank=True, default="")
    category = models.CharField(max_length=32, choices=Category.choices)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    stock = models.PositiveIntegerField(default=0)
    is_available = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.name} ({self.sku})"
