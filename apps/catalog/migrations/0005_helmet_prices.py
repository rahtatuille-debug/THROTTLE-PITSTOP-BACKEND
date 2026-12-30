from decimal import Decimal

from django.db import migrations

# Shop prices (KES) by Axor model line. Only the standard lines are priced here;
# Apex Smart Bluetooth keeps "Enquire" until the shop sets it.
PRICES = {
    "Apex": Decimal("25000"),
    "Brutale": Decimal("35000"),
    "Agera": Decimal("35000"),
    "Apex Carbon": Decimal("50000"),
}


def set_prices(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    for product in Product.objects.using(schema_editor.connection.alias).exclude(helmet={}):
        price = PRICES.get((product.helmet or {}).get("model"))
        if price is not None:
            product.price = price
            product.save(update_fields=["price"])


def clear_prices(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    for product in Product.objects.using(schema_editor.connection.alias).exclude(helmet={}):
        if (product.helmet or {}).get("model") in PRICES:
            product.price = None
            product.save(update_fields=["price"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0004_future_eyes_lights")]
    operations = [migrations.RunPython(set_prices, clear_prices)]
