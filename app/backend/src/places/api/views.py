from rest_framework import mixins, viewsets

from places.api.serializers import PlaceSerializer
from places.models import Place


class PlacesViewSet(
    viewsets.GenericViewSet,  # type: ignore[type-arg]
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
):
    queryset = Place.objects.filter(is_active=True).order_by('name')
    serializer_class = PlaceSerializer
