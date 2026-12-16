from django.db import migrations
from django.utils import timezone

PHOTO = "/static/catalog/products/future-eyes-x100.webp"

# Facts come from the product's own description (catalog 0004). The before/after
# and fitted-bike chapters need the shop's own photos, so staff add them in admin.
CHAPTERS = [
    ("problem", "After dark", "Stock lights only reach so far.",
     "On unlit roads, potholes, stalled cars and the next bend stay hidden until you're right on them. "
     "The X100 puts 18,000 lumens per pair in front of you.", ""),
    ("detail", "Four modes", "Fog, driving, strobe and a filling beam.",
     "A safe filling beam adds to the usual fog, driving and strobe modes, all from one wired switch. "
     "E57 and CE certified.", PHOTO),
    ("specs", "The numbers", "Built for the long way home.", "", ""),
    ("story", "Wired in", "Works with the controls you already use.",
     "The X100 syncs with your horn, driving beam and turn signals. "
     "Bring your bike to the pitstop at Anwar Centre, Karen, and we'll fit it.", PHOTO),
]

SPECS = [("", 18000, "lm", "Light output per pair"), ("", 180, "W", "Maximum power"),
         ("IP", 67, "", "Dust and water rating"), ("", 1, "yr", "Warranty")]


def add_launch(apps, schema_editor):
    db = schema_editor.connection.alias
    Product = apps.get_model("catalog", "Product")
    Launch = apps.get_model("launches", "Launch")
    product = Product.objects.using(db).filter(slug="future-eyes-x100").first()
    if not product or Launch.objects.using(db).filter(slug="future-eyes-x100").exists():
        return
    launch = Launch.objects.using(db).create(
        product=product, slug="future-eyes-x100", headline="X100",
        subheadline="18,000 lumens for the road after dark.", hero_image_link=PHOTO,
        is_published=True, published_at=timezone.now(),
    )
    for order, (kind, eyebrow, heading, body, image) in enumerate(CHAPTERS, start=1):
        launch.chapters.create(order=order * 10, kind=kind, eyebrow=eyebrow, heading=heading,
                               body=body, image_link=image)
    for order, (prefix, value, unit, label) in enumerate(SPECS, start=1):
        launch.specs.create(order=order, prefix=prefix, value=value, unit=unit, label=label)


def remove_launch(apps, schema_editor):
    apps.get_model("launches", "Launch").objects.using(schema_editor.connection.alias).filter(
        slug="future-eyes-x100").delete()


class Migration(migrations.Migration):
    dependencies = [("launches", "0001_initial"), ("catalog", "0004_future_eyes_lights")]
    operations = [migrations.RunPython(add_launch, remove_launch)]
