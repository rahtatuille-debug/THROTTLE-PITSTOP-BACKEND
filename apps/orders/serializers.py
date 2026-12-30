from django.db import transaction
from rest_framework import serializers
from apps.accounts.models import Bike
from apps.catalog.models import Product
from .models import Order, OrderItem


class OrderItemCreateSerializer(serializers.Serializer):
    """Not a ModelSerializer - this only validates the shape of one cart
    line as posted by the frontend ({product_id, quantity}); the actual
    OrderItem rows are built by hand in OrderCreateSerializer.create()
    so we can snapshot product_name/unit_price and decrement stock."""
    product_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    # Helmets only: the colourway name and size the customer picked.
    colour = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    size = serializers.CharField(max_length=10, required=False, allow_blank=True, default="")


class OrderCreateSerializer(serializers.ModelSerializer):
    items = OrderItemCreateSerializer(many=True, write_only=True)
    bike = serializers.PrimaryKeyRelatedField(
        queryset=Bike.objects.none(), required=False, allow_null=True,
    )

    class Meta:
        model = Order
        fields = (
            "id", "customer_name", "customer_phone", "delivery_address",
            "payment_method", "notes", "items", "bike",
        )
        read_only_fields = ("id",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # A signed-in customer can tag the order with one of their own bikes;
        # guests (and anyone else's bike ids) can't.
        request = self.context.get("request")
        if request is not None and request.user.is_authenticated:
            self.fields["bike"].queryset = Bike.objects.filter(user=request.user)

    def validate_items(self, items):
        if not items:
            raise serializers.ValidationError("Your cart is empty.")

        product_ids = [item["product_id"] for item in items]
        products = Product.objects.filter(id__in=product_ids, is_active=True)
        products_by_id = {p.id: p for p in products}

        errors = []
        for item in items:
            product = products_by_id.get(item["product_id"])
            if product is None or product.catalogue_only:
                errors.append(
                    f"Product {item['product_id']} is no longer available."
                )
                continue
            if product.helmet:
                problem = product.helmet_choice_error(item.get("colour", ""), item.get("size", ""))
                if problem:
                    errors.append(problem)
                    continue
            if product.stock is not None and item["quantity"] > product.stock:
                errors.append(
                    f"Only {product.stock} left of \"{product.name}\" "
                    f"(requested {item['quantity']})."
                )

        if errors:
            raise serializers.ValidationError(errors)

        return items

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items")
        order = Order.objects.create(**validated_data)

        # Re-fetch inside the atomic block with select_for_update so two
        # near-simultaneous checkouts for the last unit of stock can't
        # both succeed.
        product_ids = [item["product_id"] for item in items_data]
        products_by_id = {
            p.id: p
            for p in Product.objects.select_for_update().filter(id__in=product_ids)
        }

        for item in items_data:
            product = products_by_id[item["product_id"]]
            quantity = item["quantity"]
            if not product.is_active or product.catalogue_only:
                raise serializers.ValidationError("This item is unavailable for online checkout.")
            colour, size = "", ""
            if product.helmet:
                colour, size = item.get("colour", ""), item.get("size", "")
                problem = product.helmet_choice_error(colour, size)
                if problem:
                    raise serializers.ValidationError(problem)
            if product.stock is not None and quantity > product.stock:
                raise serializers.ValidationError(
                    f"Only {product.stock} left of \"{product.name}\" "
                    f"(requested {quantity})."
                )
            OrderItem.objects.create(
                order=order,
                product=product,
                product_name=product.name,
                unit_price=product.price,
                quantity=quantity,
                colour=colour,
                size=size,
            )
            if product.stock is not None:
                product.stock -= quantity
                product.save(update_fields=["stock"])

        return order


class OrderItemDetailSerializer(serializers.ModelSerializer):
    line_total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = OrderItem
        fields = ("id", "product", "product_name", "colour", "size", "unit_price", "quantity", "line_total")


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemDetailSerializer(many=True, read_only=True)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    payment_label = serializers.CharField(source="get_payment_method_display", read_only=True)
    bike = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id", "customer_name", "customer_phone", "delivery_address",
            "payment_method", "payment_label", "status", "status_label", "notes",
            "items", "total", "bike", "created_at",
        )

    def get_bike(self, order):
        return order.bike.label if order.bike_id else None


class OrderSummarySerializer(serializers.ModelSerializer):
    """One row of a customer's order history."""
    total = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    item_count = serializers.SerializerMethodField()
    item_names = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ("id", "status", "status_label", "total", "item_count", "item_names", "created_at")

    def get_item_count(self, order):
        return sum(item.quantity for item in order.items.all())

    def get_item_names(self, order):
        return [f"{item.product_name} ({item.options})" if item.options else item.product_name
                for item in order.items.all()]
