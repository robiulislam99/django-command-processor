from django.urls import path
from .views import RentalPropertyDetailAPIView, RentalPropertyReprocessAPIView

urlpatterns = [
    path("properties/<str:pk>/", RentalPropertyDetailAPIView.as_view(), name="property-detail"),
    path("properties/<str:pk>/reprocess/", RentalPropertyReprocessAPIView.as_view(), name="property-reprocess"),
]