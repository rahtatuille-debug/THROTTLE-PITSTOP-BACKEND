from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from apps.catalog.models import Product

VIDEO_TYPES = FileExtensionValidator(["mp4", "webm"])
LINK_HELP = "Or paste a link instead of uploading: a full https:// address, or a /static/ path."


def validate_link(value):
    if value and not value.startswith(("https://", "http://", "/")):
        raise ValidationError("Enter a full https:// link, or a path starting with /.")


def MediaLink(label):
    return models.CharField(label, max_length=600, blank=True, validators=[validate_link], help_text=LINK_HELP)


class Launch(models.Model):
    """A launch page for new stock, told in chapters. Price and stock always come from the product."""

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="launches")
    slug = models.SlugField(
        max_length=220, unique=True, blank=True,
        help_text="The page address: /launch/<this>. Left blank, it's made from the product name.",
    )
    headline = models.CharField(max_length=80, help_text="Shown huge on the opening screen, e.g. “X100”.")
    subheadline = models.CharField(max_length=200, blank=True, help_text="One line under the headline.")
    hero_video = models.FileField(
        upload_to="launches/video/", blank=True, validators=[VIDEO_TYPES],
        help_text="Optional opening clip: MP4 (H.264), muted, under 8 MB. The hero image shows while it loads.",
    )
    hero_video_link = MediaLink("hero video link")
    hero_image = models.ImageField(
        upload_to="launches/", blank=True,
        help_text="Opening still, landscape, at least 1920×1080. Also used if the video can't play.",
    )
    hero_image_link = MediaLink("hero image link")
    is_published = models.BooleanField("published", default=False, help_text="Tick to put the page live.")
    published_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.product.name)[:220]
        if self.is_published and not self.published_at:
            self.published_at = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.headline} launch"


class LaunchChapter(models.Model):
    PROBLEM = "problem"
    DETAIL = "detail"
    SPECS = "specs"
    COMPARE = "compare"
    FITTED = "fitted"
    STORY = "story"
    KINDS = [
        (PROBLEM, "The problem it solves"),
        (DETAIL, "Detail close-up (zooms on scroll)"),
        (SPECS, "Specs (shows the numbers below)"),
        (COMPARE, "Before / after slider"),
        (FITTED, "Fitted on real bikes (shows the photos below)"),
        (STORY, "Text and image"),
    ]

    launch = models.ForeignKey(Launch, on_delete=models.CASCADE, related_name="chapters")
    order = models.PositiveSmallIntegerField(default=0, help_text="Lower numbers come first.")
    kind = models.CharField("type", max_length=12, choices=KINDS)
    eyebrow = models.CharField(max_length=60, blank=True, help_text="Small label above the heading.")
    heading = models.CharField(max_length=160, blank=True)
    body = models.TextField(blank=True)
    image = models.ImageField(
        upload_to="launches/", blank=True,
        help_text="Detail, problem and text chapters: the photo. Before/after: the BEFORE photo.",
    )
    image_link = MediaLink("image link")
    image_after = models.ImageField(
        "after image", upload_to="launches/", blank=True,
        help_text="Before/after only: the AFTER photo, same size and framing as the before photo.",
    )
    image_after_link = MediaLink("after image link")
    before_label = models.CharField(max_length=40, blank=True, default="Without")
    after_label = models.CharField(max_length=40, blank=True, default="With")

    class Meta:
        ordering = ["order", "id"]

    def clean(self):
        if self.kind == self.COMPARE:
            missing = [label for label, file, link in (
                ("before", self.image, self.image_link), ("after", self.image_after, self.image_after_link),
            ) if not (file or link)]
            if missing:
                raise ValidationError(f"A before/after chapter needs both photos (missing: {', '.join(missing)}).")

    def __str__(self):
        return self.heading or self.get_kind_display()


class LaunchSpec(models.Model):
    launch = models.ForeignKey(Launch, on_delete=models.CASCADE, related_name="specs")
    order = models.PositiveSmallIntegerField(default=0)
    prefix = models.CharField(max_length=10, blank=True, help_text="Before the number, e.g. “IP”.")
    value = models.DecimalField(max_digits=10, decimal_places=2, help_text="The number that counts up, e.g. 18000.")
    unit = models.CharField(max_length=12, blank=True, help_text="After the number, e.g. “lm” or “W”.")
    label = models.CharField(max_length=80, help_text="What it means, e.g. “Light output per pair”.")

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.prefix}{self.value}{self.unit} {self.label}"


class LaunchPhoto(models.Model):
    launch = models.ForeignKey(Launch, on_delete=models.CASCADE, related_name="photos")
    order = models.PositiveSmallIntegerField(default=0)
    image = models.ImageField(upload_to="launches/fitted/", blank=True, help_text="Portrait or square, at least 1200 px.")
    image_link = MediaLink("image link")
    caption = models.CharField(max_length=120, blank=True, help_text="e.g. the bike it's fitted on.")

    class Meta:
        ordering = ["order", "id"]

    def clean(self):
        if not (self.image or self.image_link):
            raise ValidationError("Upload a photo or paste a link.")

    def __str__(self):
        return self.caption or f"Photo {self.order}"
