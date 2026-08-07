from rest_framework.routers import DefaultRouter

from places.api.views import PlacesViewSet

router = DefaultRouter()
router.register(r'places', PlacesViewSet, basename='place')
