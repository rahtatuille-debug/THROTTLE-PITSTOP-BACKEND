from django.db import models
from django.utils.text import slugify


class Category(models.Model):
    """e.g. Helmets, Jackets, Gloves, Spare Parts, Motorcycles."""
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True, blank=True)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Product(models.Model):
    category = models.ForeignKey(
        Category, on_delete=models.PROTECT, related_name="products"
    )
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10, decimal_places=2, help_text="Price in KES", blank=True, null=True
    )
    stock = models.PositiveIntegerField(blank=True, null=True)
    helmet = models.JSONField(default=dict, blank=True, editable=False)
    cover = models.URLField(max_length=600, blank=True, editable=False)

    @property
    def catalogue_only(self):
        """True when the product can't be ordered online (customers call instead)."""
        if self.price is None or self.price <= 0:
            return True
        if self.helmet:
            # Helmets are ordered by colourway and size; stock isn't tracked per
            # variant, so a priced helmet is orderable and staff confirm the fit.
            return False
        return self.stock is None

    is_active = models.BooleanField(
        default=True, help_text="Untick to hide from the storefront without deleting it"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            n = 1
            while Product.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                n += 1
                slug = f"{base_slug}-{n}"
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def in_stock(self):
        if self.catalogue_only:
            return False
        return self.stock is None or self.stock > 0

    def helmet_choice_error(self, colour, size):
        """Why a colour/size choice is invalid for this helmet, or None if it's fine."""
        colourway = next((c for c in self.helmet.get("colourways", []) if c.get("name") == colour), None)
        if colourway is None:
            return f'Choose a colour for "{self.name}".'
        sizes = colourway.get("sizes") or self.helmet.get("available_sizes") or []
        if size not in sizes:
            return f'Choose a size for "{self.name}" in {colour}.'
        return None

    def __str__(self):
        return self.name


class ProductImage(models.Model):
    """A product can have several photos; one marked primary for the grid/thumbnail."""
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/%Y/%m/")
    is_primary = models.BooleanField(default=False)
    alt_text = models.CharField(max_length=150, blank=True)

    class Meta:
        ordering = ["-is_primary", "id"]

    def __str__(self):
        return f"Image for {self.product.name}"
