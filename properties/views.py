from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import RentalProperty
from .serializers import RentalPropertySerializer
from .services.file_locator import iter_all_accommodation_details, build_search_price_map
from .services.processor import process_rental_property


class RentalPropertyDetailAPIView(APIView):
    """
    1. Data Retrieval & Update API
    GET  /api/properties/<id>/         -> retrieve by primary key
    PUT  /api/properties/<id>/         -> update fields directly
    """

    def get(self, request, pk):
        try:
            obj = RentalProperty.objects.get(pk=pk)
        except RentalProperty.DoesNotExist:
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(RentalPropertySerializer(obj).data)

    def put(self, request, pk):
        try:
            obj = RentalProperty.objects.get(pk=pk)
        except RentalProperty.DoesNotExist:
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        serializer = RentalPropertySerializer(obj, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class RentalPropertyReprocessAPIView(APIView):
    """
    2. JSON-Based Data Processing API
    POST /api/properties/<id>/reprocess/?date=20260708
    Re-reads the raw JSON for this property from the feed and
    re-runs it through the processor, updating the DB record.
    """

    def post(self, request, pk):
        date_str = request.query_params.get("date")
        if not date_str:
            return Response({"error": "date query param is required, e.g. ?date=20260708"}, status=400)

        try:
            obj = RentalProperty.objects.get(pk=pk)
        except RentalProperty.DoesNotExist:
            return Response({"error": "Not found"}, status=status.HTTP_404_NOT_FOUND)

        # find the matching raw record for this feed_provider_id on that date
        search_price_map = build_search_price_map(date_str)
        matching_raw = None
        for raw in iter_all_accommodation_details(date_str):
            if str(raw.get("id")) == obj.feed_provider_id:
                matching_raw = raw
                break

        if matching_raw is None:
            return Response({"error": f"No raw record found for id={obj.feed_provider_id} on date={date_str}"}, status=404)

        processed = process_rental_property(matching_raw, search_price_map)
        processed.pop("feed_provider_id", None)

        for field, value in processed.items():
            setattr(obj, field, value)
        obj.save()

        return Response(RentalPropertySerializer(obj).data)