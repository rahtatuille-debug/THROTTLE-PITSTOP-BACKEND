from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0002_order_bike")]
    operations = [
        migrations.AddField("orderitem", "colour", models.CharField(blank=True, max_length=80)),
        migrations.AddField("orderitem", "size", models.CharField(blank=True, max_length=10)),
    ]
