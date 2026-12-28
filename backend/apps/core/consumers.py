import json

from channels.generic.websocket import AsyncWebsocketConsumer


class LiveUpdatesConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        tournament_id = self.scope["url_route"]["kwargs"].get("tournament_id")
        self.group_name = f"tournament_{tournament_id}" if tournament_id else "tournament_global"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        await self.send(text_data=json.dumps({"type": "connected", "channel": self.group_name}))

    async def disconnect(self, _close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def broadcast_event(self, event):
        await self.send(text_data=json.dumps(event["data"]))
