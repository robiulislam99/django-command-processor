from django.contrib import admin

from .models import RentalProperty


@admin.register(RentalProperty)
class RentalPropertyAdmin(admin.ModelAdmin):
    list_display = (
        "external_id",
        "property_name",
        "city",
        "country",
        "price",
        "review_score",
        "is_published",
        "last_synced_at",
    )
    list_filter = ("is_published", "country", "property_type")
    search_fields = ("external_id", "property_name", "city")
    readonly_fields = ("created_at", "last_synced_at")