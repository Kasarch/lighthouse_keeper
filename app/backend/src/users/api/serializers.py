from rest_framework import serializers

from users.models import User


class CurrentUserSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = User
        fields = ('id', 'role', 'avatar_url', 'is_staff', 'created_at')
        read_only_fields = fields
