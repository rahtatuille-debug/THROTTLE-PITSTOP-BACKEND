from django.contrib import admin

from .models import Launch, LaunchChapter, LaunchPhoto, LaunchSpec


class ChapterInline(admin.StackedInline):
    model = LaunchChapter
    extra = 0
    fields = (("order", "kind"), "eyebrow", "heading", "body", ("image", "image_link"),
              ("image_after", "image_after_link"), ("before_label", "after_label"))


class SpecInline(admin.TabularInline):
    model = LaunchSpec
    extra = 0
    fields = ("order", "prefix", "value", "unit", "label")


class PhotoInline(admin.TabularInline):
    model = LaunchPhoto
    extra = 0
    fields = ("order", "image", "image_link", "caption")


@admin.register(Launch)
class LaunchAdmin(admin.ModelAdmin):
    list_display = ("headline", "product", "is_published", "published_at")
    list_filter = ("is_published",)
    search_fields = ("headline", "product__name")
    autocomplete_fields = ("product",)
    readonly_fields = ("published_at", "live_price")
    inlines = [ChapterInline, SpecInline, PhotoInline]
    fieldsets = (
        ("Product", {
            "fields": ("product", "live_price"),
            "description": "Price and stock come from the product, so they're never typed twice.",
        }),
        ("Opening screen", {"fields": ("headline", "subheadline", ("hero_video", "hero_video_link"),
                                       ("hero_image", "hero_image_link"))}),
        ("Publishing", {"fields": ("slug", "is_published", "published_at")}),
    )

    @admin.display(description="Price and stock now")
    def live_price(self, obj):
        product = obj.product if obj and obj.product_id else None
        if not product:
            return "Choose a product and save."
        price = f"KES {product.price:,.0f}" if product.price else "Enquire for price"
        stock = "enquiries only" if product.stock is None else f"{product.stock} in stock"
        return f"{price} · {stock}"
