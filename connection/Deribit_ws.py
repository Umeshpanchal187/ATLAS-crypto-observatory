import asyncio
import json
import websockets
from websockets.exceptions import ConnectionClosed

# Fix: Import settings and logger using their correct package paths
from core.config import settings
from core.logger import get_logger

log = get_logger("connection.deribit_ws")


class DeribitWSClient:
    def __init__(self, message_callback=None):
        """
        Initializes the Deribit WebSocket client.
        :param message_callback: Optional asynchronous callback function to handle incoming raw payloads.
        """
        self.url = settings.deribit_ws_url
        self.api_key = settings.api_key
        self.api_secret = settings.api_secret
        self.websocket = None
        self.msg_id = 1
        self.shutdown_event = asyncio.Event()
        self.message_callback = message_callback

    def _get_next_id(self) -> int:
        current_id = self.msg_id
        self.msg_id += 1
        return current_id

    async def _send(self, method: str, params: dict = None):
        if not self.websocket:
            return None
        msg_id = self._get_next_id()
        payload = {
            "jsonrpc": "2.0",
            "id": msg_id,
            "method": method,
            "params": params or {}
        }
        await self.websocket.send(json.dumps(payload))
        return msg_id

    async def _authenticate(self):
        log.info("authenticating_api")
        await self._send("public/auth", {
            "grant_type": "client_credentials",
            "client_id": self.api_key,
            "client_secret": self.api_secret
        })

    async def _set_heartbeat(self):
        log.info("heartbeat_setup", interval_seconds=15)
        await self._send("public/set_heartbeat", {"interval": 15})

    async def _get_instruments(self, kind: str) -> list:
        """Fetches active instruments dynamically."""
        msg_id = await self._send("public/get_instruments", {
            "currency": "BTC",
            "kind": kind,
            "expired": False
        })

        try:
            response = await self.websocket.recv()
            data = json.loads(response)
            if data.get("id") == msg_id and "result" in data:
                return [inst["instrument_name"] for inst in data["result"] if inst["is_active"]]
        except Exception as e:
            log.error("instrument_fetch_failed", kind=kind, error=str(e))
        return []

    async def _subscribe_all(self):
        """Builds subscriptions for BTC Spot, Futures, Options."""
        log.info("building_subscriptions")

        # 1. Spot BTC
        spots = await self._get_instruments("spot")
        btc_spots = [inst for inst in spots if inst.startswith("BTC_")]

        # 2. Futures
        btc_futures = await self._get_instruments("future")

        # 3. Options Chain
        btc_options = await self._get_instruments("option")

        all_instruments = btc_spots + btc_futures + btc_options
        log.info(
            "instruments_discovered",
            spots=len(btc_spots),
            futures=len(btc_futures),
            options=len(btc_options)
        )

        # Convert instruments to tick-stream channels
        channels = [f"ticker.{inst}.100ms" for inst in all_instruments]

        # Chunk subscriptions to avoid payload size errors
        chunk_size = 200
        for i in range(0, len(channels), chunk_size):
            chunk = channels[i:i + chunk_size]
            await self._send("public/subscribe", {"channels": chunk})

        log.info("subscription_requests_sent", total_channels=len(channels))

    async def _listen(self):
        try:
            async for message in self.websocket:
                data = json.loads(message)

                # Check Heartbeat requirement
                if data.get("method") == "heartbeat":
                    params = data.get("params", {})
                    if params.get("type") == "test_request":
                        await self._send("public/test")
                        continue

                # Dispatch payload back to Main flight recorder if callback is provided
                if self.message_callback:
                    await self.message_callback(message)

        except ConnectionClosed as e:
            log.warning("reconnect", reason="connection_closed", exception=str(e))
        except Exception as e:
            log.error("listener_error", error=str(e), exc_info=True)

    async def run(self):
        while not self.shutdown_event.is_set():
            try:
                log.info("connecting_ws", url=self.url)
                async with websockets.connect(self.url, max_size=None) as ws:
                    self.websocket = ws
                    log.info("connection_established")

                    await self._authenticate()
                    await self._set_heartbeat()
                    await self._subscribe_all()

                    await self._listen()
            except Exception as e:
                log.error("connection_failed", error=str(e))

            if not self.shutdown_event.is_set():
                log.info("reconnect_backoff", delay_seconds=5)
                await asyncio.sleep(5)

    async def stop(self):
        log.info("graceful_shutdown_triggered")
        self.shutdown_event.set()
        if self.websocket:
            await self.websocket.close()