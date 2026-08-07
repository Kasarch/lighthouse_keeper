from rest_framework import serializers

from places.models import Place


class PlaceSerializer(serializers.ModelSerializer):  # type: ignore[type-arg]
    class Meta:
        model = Place
        fields = '__all__'
        read_only_fields = ('id', 'created_at', 'updated_at')
