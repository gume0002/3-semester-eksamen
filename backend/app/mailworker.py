"""Mailworker: samme backendkode som API'et, men kører som egen proces.

Den afhænger ikke af en åben browser. Hver runde:
  1) sender afventende systemmails (formularmails m.fl.) – første forsøg, ingen automatisk retry
  (US2 tilføjer IMAP-hentning af kundesvar.)
Stoppes kontrolleret med SIGTERM/SIGINT (fx `docker compose stop`).
"""

from __future__ import annotations

import logging
import signal
import time
from pathlib import Path

from app.config import get_settings
from app.data.database import get_session_factory
from app.integrations.mail import SmtpTransport
from app.services import mail as mail_service
from app.services.safe_logging import log_event

logger = logging.getLogger("app.mailworker")
HEARTBEAT_FILE = Path("/tmp/mailworker-heartbeat")


class Worker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.session_factory = get_session_factory()
        self.transport = SmtpTransport(
            self.settings.smtp_host,
            self.settings.smtp_port,
            self.settings.mail_timeout_seconds,
            self.settings.mailbox_password,
        )
        self.running = True

    def stop(self, *_: object) -> None:
        self.running = False

    def run_once(self) -> None:
        mail_service.send_pending_system_mails(self.session_factory, self.transport.send)

    def run_forever(self) -> None:
        with self.session_factory() as db:
            mail_service.recover_interrupted_sends(db)
        log_event(logger, "mailworker_started")
        while self.running:
            started = time.monotonic()
            try:
                self.run_once()
                HEARTBEAT_FILE.write_text(str(int(time.time())))
            except Exception as exc:  # én fejlende runde må ikke stoppe workeren
                log_event(logger, "mailworker_round_failed", error_kind=type(exc).__name__, level=logging.ERROR)
            elapsed = time.monotonic() - started
            time.sleep(max(0.0, self.settings.mail_poll_seconds - elapsed))
        log_event(logger, "mailworker_stopped")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    worker = Worker()
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run_forever()


if __name__ == "__main__":
    main()
