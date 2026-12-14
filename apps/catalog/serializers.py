from rest_framework import serializers
from .models import Category, Product, ProductImage


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ("id", "image", "is_primary", "alt_text")


def absolute_url(request, url):
    """Covers for shop photos are stored as /static/... paths on this server."""
    return request.build_absolute_uri(url) if request and url.startswith("/") else url


class ProductListSerializer(serializers.ModelSerializer):
    """Lighter serializer for the shop grid - avoids sending full description."""
    category = CategorySerializer(read_only=True)
    primary_image = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = ("id", "name", "slug", "price", "in_stock", "category", "primary_image", "catalogue_only")

    def get_primary_image(self, obj):
        image = next(iter(obj.images.all()), None)
        if obj.helmet or not image:
            return absolute_url(self.context.get("request"), obj.cover) if obj.cover else None
        return absolute_url(self.context.get("request"), image.image.url)


class ProductDetailSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)

    class Meta:
        model = Product
        fields = (
            "id", "name", "slug", "description", "price",
            "stock", "in_stock", "category", "images", "catalogue_only", "helmet",
        )

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if instance.catalogue_only:
            data["stock"] = None
        if instance.cover and not instance.helmet and not data["images"]:
            # Shop photo shipped with the code, until staff upload their own.
            data["images"] = [{"id": None, "is_primary": True, "alt_text": instance.name,
                               "image": absolute_url(self.context.get("request"), instance.cover)}]
        return data
