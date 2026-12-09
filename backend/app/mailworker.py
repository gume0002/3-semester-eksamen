"""Mailworker: samme backendkode som API'et, men kører som egen proces.

Den afhænger ikke af en åben browser. Hver runde:
  1) sender afventende systemmails (formularmails m.fl.) – første forsøg, ingen automatisk retry
  2) henter nye mails fra alle aktive medlemsindbakker (IMAP) og knytter sikre kundesvar til tickets.
     Postkasserne læses af en lille, begrænset trådpulje; en fejl i én postkasse stopper ikke de andre.
Stoppes kontrolleret med SIGTERM/SIGINT (fx `docker compose stop`).
"""

from __future__ import annotations

import logging
import signal
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.config import get_settings
from app.data.database import get_session_factory
from app.data.repositories import member_sites as site_repo
from app.integrations.mail import ImapError, ImapReader, SmtpTransport
from app.services import mail as mail_service
from app.services.safe_logging import log_event

logger = logging.getLogger("app.mailworker")
HEARTBEAT_FILE = Path("/tmp/mailworker-heartbeat")
IMAP_WORKERS = 8  # begrænset I/O-parallelitet for ca. 50 postkasser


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
        self.reader = ImapReader(
            self.settings.imap_host,
            self.settings.imap_port,
            self.settings.mail_timeout_seconds,
            self.settings.mailbox_password,
        )
        self.pool = ThreadPoolExecutor(max_workers=IMAP_WORKERS, thread_name_prefix="imap")
        self.running = True

    def stop(self, *_: object) -> None:
        self.running = False

    def _poll(self, site_id) -> int:
        try:
            return mail_service.poll_mailbox(self.session_factory, self.reader, site_id)
        except ImapError as exc:
            log_event(logger, "mailbox_poll_failed", site_id=site_id, error_code=str(exc), level=logging.WARNING)
        except Exception as exc:
            log_event(logger, "mailbox_poll_failed", site_id=site_id, error_kind=type(exc).__name__,
                      level=logging.ERROR)
        return 0

    def run_once(self) -> None:
        mail_service.send_pending_system_mails(self.session_factory, self.transport.send)
        with self.session_factory() as db:
            site_ids = [s.id for s in site_repo.list_active(db)]
        list(self.pool.map(self._poll, site_ids))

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
