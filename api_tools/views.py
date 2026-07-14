from django.shortcuts import render

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone

from properties.models import RentalProperty
from properties.services.file_locator import iter_all_accommodation_details, build_search_price_map
from properties.services.processor import process_rental_property

from properties.serializers import RentalPropertySerializer


class RentalPropertyDetailAPIView(APIView):
    def get_object(self, external_id):
        try:
            return RentalProperty.objects.get(external_id=external_id)
        except RentalProperty.DoesNotExist:
            return None

    def get(self, request, external_id):
        obj = self.get_object(external_id)
        if obj is None:
            return Response({"error": f"No property found with external_id={external_id}"}, status=status.HTTP_404_NOT_FOUND)
        return Response(RentalPropertySerializer(obj).data)

    def put(self, request, external_id):
        obj = self.get_object(external_id)
        if obj is None:
            return Response({"error": f"No property found with external_id={external_id}"}, status=status.HTTP_404_NOT_FOUND)

        serializer = RentalPropertySerializer(obj, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RentalPropertyReprocessAPIView(APIView):
    """
    API 2: Given an external_id, fetch this property's raw record from
    TODAY's Booking.com feed, reprocess it, and update the DB record.
    No date parameter needed — always uses the current date.

    POST /api/properties/<external_id>/reprocess/
    """

    def post(self, request, external_id):
        date_str = timezone.localtime().strftime("%Y%m%d")

        try:
            obj = RentalProperty.objects.get(external_id=external_id)
        except RentalProperty.DoesNotExist:
            return Response({"error": f"No property found with external_id={external_id}"}, status=status.HTTP_404_NOT_FOUND)

        search_price_map = build_search_price_map(date_str)
        matching_raw = None
        for raw in iter_all_accommodation_details(date_str):
            if str(raw.get("id")) == obj.feed_provider_id:
                matching_raw = raw
                break

        if matching_raw is None:
            return Response(
                {"error": f"No matching record found in today's feed (date={date_str}). The feed may not be delivered yet."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            processed = process_rental_property(matching_raw, search_price_map)
            processed.pop("feed_provider_id", None)

            for field, value in processed.items():
                if value not in (None, "", [], {}):
                    setattr(obj, field, value)

            obj.save()
        except Exception as e:
            return Response({"error": f"Failed to reprocess: {e}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        return Response(RentalPropertySerializer(obj).data)