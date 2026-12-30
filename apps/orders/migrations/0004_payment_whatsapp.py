from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("orders", "0003_orderitem_colour_size")]
    operations = [
        migrations.AlterField(
            "order", "payment_method",
            models.CharField(
                choices=[("whatsapp", "Arranged on WhatsApp"), ("cod", "Cash on Delivery"), ("mpesa", "M-Pesa")],
                default="whatsapp", max_length=10,
            ),
        ),
    ]
