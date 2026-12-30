from django.db import migrations

IMG = "/static/catalog/products/"

# Future Eyes CANBUS prices, matched to the shop's Instagram.
KIT_X100_Z4 = "future-eyes-bmw-canbus-kit-x100-z4"
NEW = [
    ("Future Eyes BMW CANBUS Kit (X100)", "future-eyes-bmw-canbus-kit-x100", 55000, IMG + "future-eyes-x100.webp",
     "A pair of X100s with the CANBUS adapter, run from your BMW's own roller switch. "
     "Up to 180W and 18,000 lm. Syncs with the horn, driving beam and turn signals. "
     "Made for specific BMW models: call us to check yours."),
    ("Future Eyes BMW CANBUS Module", "future-eyes-bmw-canbus-module", 13500, "",
     "The Future Eyes CANBUS adapter on its own, so your lights run from your BMW's own controls. "
     "Made for specific BMW models: call us to check yours."),
]


def apply(apps, schema_editor):
    db = schema_editor.connection.alias
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")
    Product.objects.using(db).filter(slug=KIT_X100_Z4).update(price=62800)
    category, _ = Category.objects.using(db).get_or_create(slug="lighting", defaults={"name": "Lighting"})
    for name, slug, price, cover, description in NEW:
        Product.objects.using(db).get_or_create(slug=slug, defaults={
            "category": category, "name": name, "price": price, "cover": cover, "description": description,
        })


def revert(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    db = schema_editor.connection.alias
    Product.objects.using(db).filter(slug=KIT_X100_Z4).update(price=55499)
    for product in Product.objects.using(db).filter(slug__in=[s for _, s, *_ in NEW]):
        try:
            product.delete()
        except Exception:  # already ordered (protected): hide it instead
            product.is_active = False
            product.save(update_fields=["is_active"])


class Migration(migrations.Migration):
    dependencies = [("catalog", "0005_helmet_prices")]
    operations = [migrations.RunPython(apply, revert)]
