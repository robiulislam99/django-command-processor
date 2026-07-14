from django.urls import path
from .views import RentalPropertyDetailAPIView, RentalPropertyReprocessAPIView

urlpatterns = [
    path("properties/<str:external_id>/", RentalPropertyDetailAPIView.as_view(), name="property-detail"),
    path("properties/<str:external_id>/reprocess/", RentalPropertyReprocessAPIView.as_view(), name="property-reprocess"),
]