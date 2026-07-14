from django.contrib import admin
from django.template.response import TemplateResponse
from django.urls import path

from .models import PropertyLookupTool, PropertyReprocessTool


class NoQueryModelAdmin(admin.ModelAdmin):
    """Base class: disables add/delete/default listing, since these
    'models' have no real database table."""

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return True

    def get_urls(self):
        # Only keep the root ("changelist") URL, pointing at our custom view
        urls = super().get_urls()
        return [urls[0]] if urls else urls


@admin.register(PropertyLookupTool)
class PropertyLookupToolAdmin(NoQueryModelAdmin):
    def changelist_view(self, request, extra_context=None):
        context = {
            **self.admin_site.each_context(request),
            "title": "Retrieve / Update Property",
        }
        return TemplateResponse(request, "admin/api_tools/property_lookup.html", context)


@admin.register(PropertyReprocessTool)
class PropertyReprocessToolAdmin(NoQueryModelAdmin):
    def changelist_view(self, request, extra_context=None):
        context = {
            **self.admin_site.each_context(request),
            "title": "Reprocess from Booking.com",
        }
        return TemplateResponse(request, "admin/api_tools/property_reprocess.html", context)