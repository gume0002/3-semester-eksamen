"""Demo-steder og GreenMail-postkasser skal stemme overens."""

from pathlib import Path

from app.demo.sites import DEMO_SITES, HEAD_OFFICE_LOGIN, all_mailboxes


def _mailboxes_file() -> Path:
    for base in Path(__file__).resolve().parents:
        candidate = base / "infra" / "greenmail" / "mailboxes.txt"
        if candidate.exists():
            return candidate
    raise FileNotFoundError("infra/greenmail/mailboxes.txt")


def test_halvtreds_unikke_medlemssteder_inkl_esbjerg():
    assert len(DEMO_SITES) == 50
    assert len({s.name for s in DEMO_SITES}) == 50
    assert len({s.login for s in DEMO_SITES}) == 50
    assert len({s.mailbox for s in DEMO_SITES}) == 50
    assert any(s.login == "esbjerg@danhostel.dk" for s in DEMO_SITES)
    assert HEAD_OFFICE_LOGIN not in {s.login for s in DEMO_SITES}


def test_testpostkasser_er_fiktive_og_matcher_greenmail():
    lines = [l.strip() for l in _mailboxes_file().read_text().splitlines()]
    configured = [l for l in lines if l and not l.startswith("#")]
    assert configured == all_mailboxes()
    assert all(m.endswith("@example.org") for m in configured)
