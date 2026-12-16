from django.db import migrations

IMG = "/static/catalog/products/"

# Future Eyes lights from the shop's catalogue: (name, price in KES, cover file, description).
# The F150 Pro is already on the site from 0003.
LIGHTS = [
    ("Future Eyes X80 Pro", 45000, "future-eyes-x80-pro",
     "Galaxy series auxiliary lights. 12,000 lm per pair, up to 120W, wired switch. "
     "Low fog, low fog + driving beam and strobe, in yellow or white. "
     "Syncs with your horn, driving beam and turn signals. IP67, one-year warranty."),
    ("Future Eyes X100", 50000, "future-eyes-x100",
     "Galaxy series auxiliary lights. 18,000 lm per pair, up to 180W, wired switch. "
     "Adds a safe filling beam to the usual fog, driving and strobe modes. "
     "Syncs with your horn, driving beam and turn signals. E57 and CE certified. IP67, one-year warranty."),
    ("Future Eyes BMW CANBUS Kit (X100 + Z4)", 55499, "future-eyes-bmw-canbus-kit-x100-z4",
     "A pair of X100s and a pair of Z4s with the CANBUS adapter, run from your BMW's own roller switch. "
     "Up to 280W and 28,000 lm across both pairs. Syncs with the horn, driving beam and turn signals. "
     "Made for specific BMW models: call us to check yours."),
    ("Future Eyes C100", 50000, "future-eyes-c100",
     "5-inch, 180W round CNC aluminium pod light for 4x4s, trucks, UTVs and boats. "
     "White and amber high/low beam, strobe and a flowing DRL. Blue-coated glass lenses. IP67."),
    ("Future Eyes C4", 35000, "future-eyes-c4",
     "4.5-inch, 120W CNC aluminium pod light for 4x4s, trucks, UTVs and boats. "
     "Flood and spot combo beam, strobe and DRL. IP67."),
]


def slugify(text):
    from django.utils.text import slugify as django_slugify
    return django_slugify(text)


def add_lights(apps, schema_editor):
    db = schema_editor.connection.alias
    Category = apps.get_model("catalog", "Category")
    Product = apps.get_model("catalog", "Product")
    category, _ = Category.objects.using(db).get_or_create(slug="lighting", defaults={"name": "Lighting"})
    for name, price, cover, description in reversed(LIGHTS):
        # Stock stays blank: customers call to enquire until staff enter a stock count.
        Product.objects.using(db).get_or_create(slug=slugify(name), defaults={
            "category": category, "name": name, "price": price, "description": description,
            "cover": IMG + cover + ".webp",
        })


def remove_lights(apps, schema_editor):
    Product = apps.get_model("catalog", "Product")
    Product.objects.using(schema_editor.connection.alias).filter(
        slug__in=[slugify(n) for n, *_ in LIGHTS], helmet={}).delete()


class Migration(migrations.Migration):
    dependencies = [("catalog", "0003_shop_products")]
    operations = [migrations.RunPython(add_lights, remove_lights)]
