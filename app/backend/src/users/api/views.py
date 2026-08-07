from typing import cast

from drf_spectacular.utils import extend_schema
from rest_framework.generics import RetrieveAPIView

from authentication.api.serializers import ErrorSerializer
from users.api.serializers import CurrentUserSerializer
from users.models import User


@extend_schema(tags=['users'], responses={200: CurrentUserSerializer, 401: ErrorSerializer})
class CurrentUserView(RetrieveAPIView):  # type: ignore[type-arg]
    serializer_class = CurrentUserSerializer

    def get_object(self) -> User:
        return cast(User, self.request.user)
