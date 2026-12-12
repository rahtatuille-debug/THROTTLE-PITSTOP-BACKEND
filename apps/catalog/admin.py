from django import forms
from django.contrib import admin
from django.utils.html import format_html_join

from .models import Category, Product, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ("name", "category", "description", "price", "stock", "is_active")
        labels = {"price": "Price (KES)", "stock": "Units in stock", "is_active": "Show in shop"}
        widgets = {"description": forms.Textarea(attrs={"rows": 4})}
        help_texts = {
            "price": "Leave blank to show “Enquire for price”.",
            "stock": "Leave blank for enquiries only. Enter 0 for sold out.",
            "is_active": "Switch off to hide this product without deleting it.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.helmet:
            self.fields["stock"].help_text = (
                "Total across all colours and sizes. Staff only. Customers call to confirm fit and availability."
            )
            self.fields["price"].help_text = "Shown in the shop when set. Helmet orders stay by phone."

    def clean_price(self):
        price = self.cleaned_data["price"]
        if price is not None and price <= 0:
            raise forms.ValidationError("Enter a positive price or leave it blank for enquiries.")
        return price


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductForm
    list_display = ("name", "category", "price", "stock", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name", "description")
    list_per_page = 24
    ordering = ("-created_at", "-pk")
    change_list_template = "shop/products.html"
    change_form_template = "shop/edit.html"
    actions = None

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("category").prefetch_related("images")

    def get_inline_instances(self, request, obj=None):
        if obj and obj.helmet:
            return []
        return super().get_inline_instances(request, obj)

    inlines = [ProductImageInline]

    def get_readonly_fields(self, request, obj=None):
        return ("options",) if obj and obj.helmet else ()

    @admin.display(description="Colours and sizes")
    def options(self, obj):
        return format_html_join("", '<div class="option"><img src="{}" alt="" width="64" height="64">'
                                '<div><strong>{}</strong><br>{}</div></div>',
                                ((c["images"][0]["url"], c["name"], ", ".join(c["sizes"]))
                                 for c in obj.helmet["colourways"]))

    def get_fieldsets(self, request, obj=None):
        sections = [
            ("Product details", {"fields": ("name", "category", "description")}),
            ("Price and availability", {"fields": ("price", "stock", "is_active")}),
        ]
        if obj and obj.helmet:
            sections.append(("Axor gallery", {"fields": ("options",)}))
        return sections

    def changelist_view(self, request, extra_context=None):
        # Blank filter values mean "all" in the staff form.
        params = request.GET.copy()
        for key in ("category__id__exact", "is_active__exact"):
            if params.get(key) == "":
                del params[key]
        request.GET = params
        return super().changelist_view(request, {
            "categories": Category.objects.all(),
            "chosen": request.GET.get("category__id__exact", ""),
            "visibility": request.GET.get("is_active__exact", ""),
            **(extra_context or {}),
        })


admin.site.index_template = "shop/home.html"
