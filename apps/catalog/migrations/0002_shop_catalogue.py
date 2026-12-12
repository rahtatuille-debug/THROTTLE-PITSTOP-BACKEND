import json
from pathlib import Path

from django.db import migrations, models


def import_helmets(apps, schema_editor):
    db = schema_editor.connection.alias
    categories = apps.get_model("catalog", "Category").objects.using(db)
    products = apps.get_model("catalog", "Product").objects.using(db)
    category, _ = categories.get_or_create(slug="helmets", defaults={"name": "Helmets"})
    records = json.loads((Path(__file__).parents[1] / "axor.json").read_text())
    for record in reversed(records):
        slug = record.pop("slug")
        products.get_or_create(slug=slug, defaults={
            "category": category, "name": record.pop("name"),
            "description": record.pop("description"),
            "cover": record["colourways"][0]["images"][0]["url"],
            "helmet": record,
        })


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]
    operations = [
        migrations.AlterField("product", "price", models.DecimalField(
            max_digits=10, decimal_places=2, blank=True, null=True, help_text="Price in KES")),
        migrations.AlterField("product", "stock", models.PositiveIntegerField(blank=True, null=True)),
        migrations.AddField("product", "helmet", models.JSONField(default=dict, blank=True, editable=False)),
        migrations.AddField("product", "cover", models.URLField(max_length=600, blank=True, editable=False)),
        migrations.RunPython(import_helmets),
    ]
