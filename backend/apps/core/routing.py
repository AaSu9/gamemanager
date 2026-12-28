from django.urls import re_path

from apps.core.consumers import LiveUpdatesConsumer

websocket_urlpatterns = [
    re_path(r"^ws/live/$", LiveUpdatesConsumer.as_asgi()),
    re_path(r"^ws/tournaments/(?P<tournament_id>[0-9a-f-]+)/$", LiveUpdatesConsumer.as_asgi()),
]
