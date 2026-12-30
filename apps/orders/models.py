from django.db import models


class Order(models.Model):
    STATUS_PENDING = "pending"
    STATUS_CONFIRMED = "confirmed"
    STATUS_DISPATCHED = "dispatched"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_CONFIRMED, "Confirmed"),
        (STATUS_DISPATCHED, "Dispatched"),
        (STATUS_DELIVERED, "Delivered"),
        (STATUS_CANCELLED, "Cancelled"),
    ]
    PAYMENT_WHATSAPP = "whatsapp"
    PAYMENT_COD = "cod"
    PAYMENT_MPESA = "mpesa"
    PAYMENT_CHOICES = [
        # Orders placed on the site are finished on WhatsApp: the shop confirms
        # stock, delivery and payment there. COD/M-Pesa remain for older orders.
        (PAYMENT_WHATSAPP, "Arranged on WhatsApp"),
        (PAYMENT_COD, "Cash on Delivery"),
        (PAYMENT_MPESA, "M-Pesa"),
    ]

    # Checkout is guest-friendly (design decision 2.4) - user is optional
    # and only ever set when the shopper happened to be logged in.
    user = models.ForeignKey(
        "accounts.User", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="orders",
    )
    # Which of the customer's bikes the order is for (optional, signed-in
    # customers only) - so the shop can check parts fit before dispatch.
    bike = models.ForeignKey(
        "accounts.Bike", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="orders",
    )
    customer_name = models.CharField(max_length=150)
    customer_phone = models.CharField(max_length=20)
    delivery_address = models.TextField()
    payment_method = models.CharField(max_length=10, choices=PAYMENT_CHOICES, default=PAYMENT_WHATSAPP)
    status = models.CharField(
        max_length=12, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    @property
    def total(self):
        return sum(item.line_total for item in self.items.all())

    def __str__(self):
        return f"Order #{self.pk} - {self.customer_name}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    # PROTECT, matching apps.catalog.Product.category: a product that has
    # ever been ordered should not be hard-deletable. The shop should
    # deactivate it (Product.is_active = False) instead.
    product = models.ForeignKey(
        "catalog.Product", on_delete=models.PROTECT, related_name="order_items"
    )
    # Snapshots, not live lookups (design decision 2.2) - so price changes
    # or product renames after the fact never alter a past order.
    product_name = models.CharField(max_length=200)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField()
    # The customer's pick for helmets (blank for everything else).
    colour = models.CharField(max_length=80, blank=True)
    size = models.CharField(max_length=10, blank=True)

    @property
    def line_total(self):
        return self.unit_price * self.quantity

    @property
    def options(self):
        return ", ".join(v for v in (self.colour, self.size) if v)

    def __str__(self):
        name = f"{self.product_name} ({self.options})" if self.options else self.product_name
        return f"{self.quantity} x {name}"
