from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from rest_framework import status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.accounts.permissions import IsAdminRole
from apps.accounts.serializers import (
    LoginSerializer,
    UserCreateUpdateSerializer,
    UserSerializer,
)
from apps.core.services import record_audit


class CsrfCookieView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        token = get_token(request)
        return Response({"csrfToken": token})


class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = authenticate(
            request,
            username=ser.validated_data["username"],
            password=ser.validated_data["password"],
        )
        if user is None or not user.is_active:
            record_audit(
                action="AUTH_LOGIN_FAILED",
                entity_type="User",
                summary=f"Failed login attempt for username={ser.validated_data['username']}",
                request=request,
            )
            return Response(
                {"detail": "Invalid credentials or inactive account."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        login(request, user)
        record_audit(
            actor=user,
            action="AUTH_LOGIN",
            entity_type="User",
            entity_id=user.id,
            summary=f"User {user.username} ({user.role}) logged in.",
            request=request,
        )
        return Response(UserSerializer(user).data)


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        record_audit(
            actor=request.user,
            action="AUTH_LOGOUT",
            entity_type="User",
            entity_id=request.user.id,
            summary=f"User {request.user.username} logged out.",
            request=request,
        )
        logout(request)
        return Response({"detail": "Logged out successfully."})


class MeView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if not request.user.is_authenticated:
            return Response({"authenticated": False, "user": None})
        return Response({"authenticated": True, "user": UserSerializer(request.user).data})


class AdminUserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().prefetch_related("assigned_sports").order_by("username")
    permission_classes = [IsAdminRole]
    search_fields = ["username", "email", "first_name", "last_name"]
    filterset_fields = ["role", "is_active"]

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return UserCreateUpdateSerializer
        return UserSerializer

    def perform_create(self, serializer):
        user = serializer.save()
        record_audit(
            actor=self.request.user,
            action="USER_CREATED",
            entity_type="User",
            entity_id=user.id,
            summary=f"Created user {user.username} with role {user.role}.",
            request=self.request,
        )

    def perform_update(self, serializer):
        user = serializer.save()
        record_audit(
            actor=self.request.user,
            action="USER_UPDATED",
            entity_type="User",
            entity_id=user.id,
            summary=f"Updated user {user.username} (role={user.role}, active={user.is_active}).",
            request=self.request,
        )
