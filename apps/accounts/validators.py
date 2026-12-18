import re

from rest_framework import serializers

PHONE_RE = re.compile(r"^(\+254|254|0)\d{7,12}$")


def clean_phone(value, required=True):
    """Loose Kenyan phone check (0712 345 678, +254712345678), returned tidy.

    Matches the storefront's checkout check: enough to catch typos, not a
    full numbering-plan validator.
    """
    value = (value or "").strip()
    if not value:
        if required:
            raise serializers.ValidationError("Enter a phone number.")
        return ""
    compact = re.sub(r"[\s-]", "", value)
    if not PHONE_RE.match(compact):
        raise serializers.ValidationError("Enter a valid phone number, e.g. 0712345678 or +254712345678.")
    return compact
