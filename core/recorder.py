import os
import time
import json
import aiofiles
from datetime import datetime, timezone


class MarketFlightRecorder:
    """
    An append-only, lossless data sink for raw market messages.
    Preserves exact payload and arrival order with nanosecond precision.
    """

    def __init__(self, storage_dir: str = "data/raw"):
        self.storage_dir = storage_dir
        self.current_date = None
        self.file_handle = None

        # Ensure the storage directory exists
        os.makedirs(self.storage_dir, exist_ok=True)

    async def _get_file_handle(self):
        """
        Retrieves the active file handle. Automatically rotates files
        at midnight UTC so they don't become infinitely large.
        """
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        if self.current_date != today:
            if self.file_handle:
                await self.file_handle.close()

            self.current_date = today
            # Strict append-only mode ('a') ensures we never overwrite data
            filepath = os.path.join(self.storage_dir, f"deribit_ticks_{today}.jsonl")
            self.file_handle = await aiofiles.open(filepath, mode='a', encoding='utf-8')

        return self.file_handle

    async def record(self, raw_message: str):
        """
        Records the message EXACTLY as received.
        No parsing, no transformations.
        """
        # 1. Capture the timestamp the exact nanosecond this is called
        arrival_ts_ns = time.time_ns()

        # 2. Package it without altering the raw payload
        record_entry = {
            "recv_ts_ns": arrival_ts_ns,
            "payload": raw_message
        }

        # 3. Write to disk
        f = await self._get_file_handle()

        # We dump our wrapper, but the raw_message remains an untouched string inside it
        await f.write(json.dumps(record_entry) + "\n")

        # 4. Flush the buffer to disk to ensure lossless storage if the app crashes
        await f.flush()

    async def close(self):
        """Gracefully close the file handle during shutdown."""
        if self.file_handle:
            await self.file_handle.close()