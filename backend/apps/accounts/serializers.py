from rest_framework import serializers

from apps.accounts.models import User, UserRole


class UserSerializer(serializers.ModelSerializer):
    assigned_sport_ids = serializers.PrimaryKeyRelatedField(
        source="assigned_sports",
        many=True,
        read_only=True,
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone",
            "is_active",
            "assigned_sport_ids",
            "last_login",
            "date_joined",
        ]
        read_only_fields = ["id", "last_login", "date_joined"]


class UserCreateUpdateSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone",
            "is_active",
            "assigned_sports",
            "password",
        ]

    def validate_role(self, value):
        if value not in UserRole.values:
            raise serializers.ValidationError("Role must be ADMIN, EDITOR, or VIEWER.")
        return value

    def create(self, validated_data):
        assigned = validated_data.pop("assigned_sports", [])
        password = validated_data.pop("password", None)
        user = User(**validated_data)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save()
        if assigned:
            user.assigned_sports.set(assigned)
        return user

    def update(self, instance, validated_data):
        assigned = validated_data.pop("assigned_sports", None)
        password = validated_data.pop("password", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        if assigned is not None:
            instance.assigned_sports.set(assigned)
        return instance


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)
