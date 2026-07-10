import asyncio
import sys
import signal
from core.config import settings
from core.logger import get_logger
from core.recorder import MarketFlightRecorder
from connection.Deribit_ws import DeribitWSClient

log = get_logger("engine.main")


async def main():
    # 1. Initialize the recorder
    recorder = MarketFlightRecorder()

    # 2. Define the callback that receives the WS messages and passes them to the recorder
    async def handle_message(raw_msg: str):
        await recorder.record(raw_msg)

    # 3. Initialize the client, passing our callback handler
    client = DeribitWSClient(message_callback=handle_message)

    # Configure signal handlers for clean exit
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, lambda: asyncio.create_task(client.stop()))
        except NotImplementedError:
            pass

    try:
        log.info(
            "startup",
            recording_path=settings.recording_path,
            symbols=settings.symbols,
            log_level=settings.log_level
        )
        await client.run()
    except KeyboardInterrupt:
        log.warning("shutdown_triggered", reason="keyboard_interrupt")
    finally:
        await client.stop()
        await recorder.close()
        log.info("shutdown_complete")


if __name__ == "__main__":
    if sys.platform == 'win32':
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass