from django.db import models


class PropertyLookupTool(models.Model):
    """
    Not a real data model — exists only so Django Admin can register it
    as a clickable tool in the sidebar. No database table is created
    or queried; the admin view for this model is fully custom.
    """
    class Meta:
        managed = False          # Django will not create/migrate a table for this
        verbose_name = "Retrieve / Update Property"
        verbose_name_plural = "Retrieve / Update Property"
        app_label = "api_tools"


class PropertyReprocessTool(models.Model):
    """
    Same idea — a clickable Admin entry that reprocesses a property
    from the Booking.com feed via a custom form, no DB table involved.
    """
    class Meta:
        managed = False
        verbose_name = "Reprocess from Booking.com"
        verbose_name_plural = "Reprocess from Booking.com"
        app_label = "api_tools"