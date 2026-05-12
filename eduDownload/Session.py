"""HTTP session and Moodle login handling for eduDownload."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx
from bs4 import BeautifulSoup

from .exceptions import LoginFailedError, TokenNotFoundError
from .utils import BASE_URL, clean_text, normalize_url, redact_sensitive

LOGGER = logging.getLogger("eduDownload.session")

LOGIN_URL = f"{BASE_URL}/login/index.php"
DASHBOARD_URL = f"{BASE_URL}/my/"
MOODLE_AJAX_URL = f"{BASE_URL}/lib/ajax/service.php"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0 Safari/537.36 eduDownload/0.3"
)

LOGIN_ERROR_TEXT_RE = re.compile(
    r"("
    r"invalid\s+login|"
    r"incorrect\s+(username|password)|"
    r"username\s+or\s+password|"
    r"login\s+failed|"
    r"ungültig(e|er|es)?\s+(anmeldung|login|benutzername|passwort)|"
    r"falsche[rs]?\s+(benutzername|passwort)|"
    r"benutzername\s+oder\s+passwort|"
    r"anmeldung\s+fehlgeschlagen"
    r")",
    flags=re.IGNORECASE,
)


@dataclass
class LoginVerification:
    """Signals used to decide whether Moodle login succeeded."""

    dashboard_reachable: bool
    user_id: int | None
    logout_link_present: bool
    login_error_visible: bool

    @property
    def successful(self) -> bool:
        return (
            self.dashboard_reachable
            and self.user_id is not None
            and self.user_id != 0
            and self.logout_link_present
            and not self.login_error_visible
        )


class EduSession:
    """Owns one authenticated httpx session and keeps Moodle cookies alive."""

    def __init__(self, *, base_url: str = BASE_URL, timeout: float = 30.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.client = httpx.AsyncClient(
            follow_redirects=True,
            timeout=httpx.Timeout(timeout),
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "de-AT,de;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        )
        self.last_dashboard_html: str | None = None

    async def __aenter__(self) -> "EduSession":
        return self

    async def __aexit__(self, exc_type: Any, exc: Any, traceback: Any) -> None:
        await self.close()

    async def close(self) -> None:
        await self.client.aclose()

    async def get(self, url: str, **kwargs: Any) -> httpx.Response:
        absolute_url = normalize_url(url, self.base_url)
        LOGGER.debug("GET %s", redact_sensitive(absolute_url))
        response = await self.client.get(absolute_url, **kwargs)
        return response

    async def post(self, url: str, *, data: dict[str, str], **kwargs: Any) -> httpx.Response:
        absolute_url = normalize_url(url, self.base_url)
        safe_keys = ", ".join(
            sorted(
                key
                for key in data
                if key.lower() not in {"password", "logintoken", "sesskey", "token", "cookie"}
            )
        )
        LOGGER.debug("POST %s with fields: %s", redact_sensitive(absolute_url), safe_keys)
        response = await self.client.post(absolute_url, data=data, **kwargs)
        return response

    async def ajax_call(
        self,
        methodname: str,
        args: dict[str, Any],
        *,
        html: str | None = None,
    ) -> Any:
        """Call a Moodle AJAX webservice using the active authenticated session."""

        sesskey = self.extract_sesskey(html or self.last_dashboard_html or "")
        if not sesskey:
            raise LoginFailedError("Moodle sesskey was not found for AJAX course loading.")

        LOGGER.debug("Moodle AJAX call: %s", methodname)
        response = await self.client.post(
            MOODLE_AJAX_URL,
            params={"sesskey": sesskey, "info": methodname},
            json=[{"index": 0, "methodname": methodname, "args": args}],
            headers={"Accept": "application/json", "Content-Type": "application/json"},
        )
        response.raise_for_status()

        payload = response.json()
        if isinstance(payload, list) and payload:
            first = payload[0]
            if isinstance(first, dict) and first.get("error"):
                exception = first.get("exception") or {}
                message = exception.get("message") if isinstance(exception, dict) else None
                raise LoginFailedError(str(message or f"Moodle AJAX method failed: {methodname}"))
            if isinstance(first, dict):
                return first.get("data")
        return payload

    async def login(self, username: str, password: str) -> None:
        """Perform a normal Moodle login and validate the resulting dashboard."""

        login_page = await self.get(LOGIN_URL)
        login_page.raise_for_status()

        login_form = self._parse_login_form(login_page.text)
        payload = {
            "username": username,
            "password": password,
            "logintoken": login_form["logintoken"],
            "anchor": login_form.get("anchor", ""),
        }

        action_url = login_form.get("action") or LOGIN_URL
        try:
            await self.post(action_url, data=payload)
        finally:
            payload["password"] = ""

        dashboard = await self.get(DASHBOARD_URL)
        dashboard.raise_for_status()
        self.last_dashboard_html = dashboard.text

        verification = self.verify_login_success(dashboard)
        LOGGER.debug(
            "Login verification: dashboard=%s, user_id_present=%s, logout=%s, login_error=%s",
            verification.dashboard_reachable,
            verification.user_id is not None and verification.user_id != 0,
            verification.logout_link_present,
            verification.login_error_visible,
        )

        if not verification.successful:
            raise LoginFailedError(
                "Login failed. Check username/password or whether this account requires SSO/Bildungsportal."
            )

    def _parse_login_form(self, html: str) -> dict[str, str]:
        soup = BeautifulSoup(html, "lxml")
        form = soup.select_one("form.login-form") or soup.select_one("form#login") or soup.find("form")
        if form is None:
            raise TokenNotFoundError("Login form was not found on the Eduvidual login page.")

        token_input = form.select_one('input[name="logintoken"]')
        token = token_input.get("value") if token_input else None
        if not token:
            raise TokenNotFoundError("logintoken was not found on the Eduvidual login page.")

        anchor_input = form.select_one('input[name="anchor"]')
        action = form.get("action") or LOGIN_URL

        return {
            "logintoken": str(token),
            "anchor": str(anchor_input.get("value", "")) if anchor_input else "",
            "action": normalize_url(str(action), self.base_url),
        }

    def verify_login_success(self, response: httpx.Response) -> LoginVerification:
        """Check the signals required by the docs for a successful login."""

        html = response.text
        soup = BeautifulSoup(html, "lxml")

        final_url = str(response.url)
        dashboard_reachable = response.status_code == 200 and "/my/" in final_url
        user_id = self._extract_user_id(html)
        logout_link_present = self._has_logout_link(soup)
        login_error_visible = self._has_login_error(soup)

        return LoginVerification(
            dashboard_reachable=dashboard_reachable,
            user_id=user_id,
            logout_link_present=logout_link_present,
            login_error_visible=login_error_visible,
        )

    @staticmethod
    def _extract_user_id(html: str) -> int | None:
        patterns = (
            r"\buserId\s*:\s*['\"]?(\d+)",
            r"\buserid\s*:\s*['\"]?(\d+)",
            r"['\"]userId['\"]\s*:\s*['\"]?(\d+)",
            r"['\"]userid['\"]\s*:\s*['\"]?(\d+)",
        )
        for pattern in patterns:
            match = re.search(pattern, html, flags=re.IGNORECASE)
            if match:
                try:
                    return int(match.group(1))
                except ValueError:
                    return None
        return None

    @staticmethod
    def extract_sesskey(html: str) -> str | None:
        """Extract Moodle sesskey from M.cfg without logging or persisting it."""

        patterns = (
            r"['\"]sesskey['\"]\s*:\s*['\"]([^'\"]+)",
            r"\bsesskey\s*:\s*['\"]([^'\"]+)",
            r"\bsesskey\s*=\s*['\"]([^'\"]+)",
        )
        for pattern in patterns:
            match = re.search(pattern, html, flags=re.IGNORECASE)
            if match:
                return match.group(1)
        return None

    @staticmethod
    def _has_logout_link(soup: BeautifulSoup) -> bool:
        logout_link = soup.find("a", href=re.compile(r"/login/logout\.php", flags=re.IGNORECASE))
        if logout_link is not None:
            return True

        for link in soup.find_all("a"):
            text = clean_text(link.get_text(" ", strip=True)).lower()
            if text in {"logout", "log out", "abmelden"}:
                return True
        return False

    @staticmethod
    def _has_login_error(soup: BeautifulSoup) -> bool:
        strong_error_selectors = (
            "#loginerrormessage",
            ".loginerrormessage",
            ".login-error",
            '[data-region="login-error"]',
        )
        for node in soup.select(", ".join(strong_error_selectors)):
            text = clean_text(node.get_text(" ", strip=True)).lower()
            if text:
                return True

        for node in soup.select(".alert-danger, .alert-error"):
            text = clean_text(node.get_text(" ", strip=True))
            if LOGIN_ERROR_TEXT_RE.search(text):
                return True
        return False
