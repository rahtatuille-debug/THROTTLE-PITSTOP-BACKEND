from decimal import Decimal

from django.db import migrations

# Shop prices (KES) by Axor model line.
PRICES = {
    "Apex": Decimal("25000"),
    "Apex Carbon": Decimal("50000"),
    "Brutale": Decimal("35000"),
    "Agera": Decimal("35000"),
    "X-Cross": Decimal("25000"),
    "X-Cross Dual Visor": Decimal("25000"),
    "Hunter": Decimal("25000"),
    "Street": Decimal("25000"),
    "Saber": Decimal("25000"),
    "Kylo": Decimal("28000"),
}

# Lines the shop doesn't carry: hidden from the storefront (not deleted).
HIDDEN = {"Apex Smart Bluetooth", "Retro Jet", "Retro Jet Carbon", "MX Carbon", "Retro Moto-X"}


def helmets(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    return Product.objects.using(schema_editor.connection.alias).exclude(helmet={})


def apply(apps, schema_editor):
    for product in helmets(apps, schema_editor):
        model = (product.helmet or {}).get("model")
        if model in PRICES:
            product.price = PRICES[model]
            product.save(update_fields=["price"])
        elif model in HIDDEN:
            product.is_active = False
            product.save(update_fields=["is_active"])


def revert(apps, schema_editor):
    for product in helmets(apps, schema_editor):
        model = (product.helmet or {}).get("model")
        if model in PRICES:
            product.price = None
            product.save(update_fields=["price"])
        elif model in HIDDEN:
            product.is_active = True
            product.save(update_fields=["is_active"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0004_future_eyes_lights")]
    operations = [migrations.RunPython(apply, revert)]
