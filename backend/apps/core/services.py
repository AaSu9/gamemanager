from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from apps.core.models import AuditLog, TournamentEvent


def record_audit(
    *,
    actor=None,
    action: str,
    entity_type: str,
    entity_id: str = "",
    summary: str = "",
    changes: dict | None = None,
    request=None,
) -> AuditLog:
    ip = None
    ua = ""
    if request is not None:
        xff = request.META.get("HTTP_X_FORWARDED_FOR")
        ip = xff.split(",")[0].strip() if xff else request.META.get("REMOTE_ADDR")
        ua = request.META.get("HTTP_USER_AGENT", "")[:500]
        if actor is None and getattr(request, "user", None) and request.user.is_authenticated:
            actor = request.user
    return AuditLog.objects.create(
        actor=actor,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id),
        summary=summary,
        changes=changes or {},
        ip_address=ip,
        user_agent=ua,
    )


def emit_realtime_event(
    *,
    event_type: str,
    tournament_id=None,
    entity_type: str = "",
    entity_id: str = "",
    payload: dict | None = None,
) -> TournamentEvent:
    """
    Persist monotonic TournamentEvent (durable fallback for polling/reconnect)
    and best-effort broadcast via Channels layer (Redis or InMemory).
    """
    ev = TournamentEvent.objects.create(
        tournament_id=tournament_id,
        event_type=event_type,
        entity_type=entity_type,
        entity_id=str(entity_id),
        payload=payload or {},
    )
    message = {
        "seq_id": ev.seq_id,
        "event_id": str(ev.event_id),
        "event_type": ev.event_type,
        "tournament_id": str(tournament_id) if tournament_id else None,
        "entity_type": ev.entity_type,
        "entity_id": ev.entity_id,
        "payload": ev.payload,
        "created_at": ev.created_at.isoformat(),
    }
    try:
        layer = get_channel_layer()
        if layer is not None:
            async_to_sync(layer.group_send)(
                "tournament_global",
                {"type": "broadcast_event", "data": message},
            )
            if tournament_id:
                async_to_sync(layer.group_send)(
                    f"tournament_{tournament_id}",
                    {"type": "broadcast_event", "data": message},
                )
    except Exception:
        # Event is already persisted in TournamentEvent for cursor polling fallback
        pass
    return ev
