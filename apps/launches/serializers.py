from rest_framework import serializers

from apps.catalog.serializers import ProductListSerializer, absolute_url
from .models import Launch, LaunchChapter, LaunchPhoto, LaunchSpec


def media(serializer, file, link):
    """An uploaded file wins; otherwise the pasted link. Relative paths become absolute."""
    url = file.url if file else link
    return absolute_url(serializer.context.get("request"), url) if url else None


class ChapterSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()
    image_after = serializers.SerializerMethodField()

    class Meta:
        model = LaunchChapter
        fields = ("kind", "eyebrow", "heading", "body", "image", "image_after", "before_label", "after_label")

    def get_image(self, obj):
        return media(self, obj.image, obj.image_link)

    def get_image_after(self, obj):
        return media(self, obj.image_after, obj.image_after_link)


class SpecSerializer(serializers.ModelSerializer):
    value = serializers.FloatField()

    class Meta:
        model = LaunchSpec
        fields = ("prefix", "value", "unit", "label")


class PhotoSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = LaunchPhoto
        fields = ("image", "caption")

    def get_image(self, obj):
        return media(self, obj.image, obj.image_link)


class LaunchSummarySerializer(serializers.ModelSerializer):
    product = ProductListSerializer(read_only=True)
    hero_image = serializers.SerializerMethodField()

    class Meta:
        model = Launch
        fields = ("slug", "headline", "subheadline", "hero_image", "published_at", "product")

    def get_hero_image(self, obj):
        return media(self, obj.hero_image, obj.hero_image_link) or self.fields["product"].to_representation(
            obj.product).get("primary_image")


class LaunchSerializer(LaunchSummarySerializer):
    hero_video = serializers.SerializerMethodField()
    chapters = ChapterSerializer(many=True, read_only=True)
    specs = SpecSerializer(many=True, read_only=True)
    photos = PhotoSerializer(many=True, read_only=True)

    class Meta(LaunchSummarySerializer.Meta):
        fields = LaunchSummarySerializer.Meta.fields + ("hero_video", "chapters", "specs", "photos")

    def get_hero_video(self, obj):
        return media(self, obj.hero_video, obj.hero_video_link)
