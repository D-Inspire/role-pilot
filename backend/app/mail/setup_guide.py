"""The in-app setup guide for connecting a mailbox (MAIL-006a, PRD §E.10). Web and mobile both render this.

Links point to each provider's own console pages; the user does every step in *their* account.
"""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings

GMAIL_SCOPES = ["openid", "email", "https://www.googleapis.com/auth/gmail.send"]
MICROSOFT_SCOPES = ["offline_access", "User.Read", "Mail.Send"]

SMTP_PRESETS: list[dict[str, Any]] = [
    {"key": "gmail", "label": "Gmail / Google Workspace", "host": "smtp.gmail.com", "port": 587, "security": "starttls",
     "two_step_url": "https://myaccount.google.com/signinoptions/twosv",
     "app_password_url": "https://myaccount.google.com/apppasswords",
     "note": "Turn on 2-Step Verification first. Your Workspace admin may have turned app passwords off."},
    {"key": "yahoo", "label": "Yahoo Mail", "host": "smtp.mail.yahoo.com", "port": 465, "security": "ssl",
     "two_step_url": "https://login.yahoo.com/account/security",
     "app_password_url": "https://login.yahoo.com/account/security/app-passwords", "note": ""},
    {"key": "zoho", "label": "Zoho Mail", "host": "smtp.zoho.com", "port": 465, "security": "ssl",
     "two_step_url": "https://accounts.zoho.com/home#security/mfa",
     "app_password_url": "https://accounts.zoho.com/home#security/app_password",
     "note": "Use smtp.zoho.eu or smtp.zoho.in if your account is in that region."},
    {"key": "icloud", "label": "iCloud Mail", "host": "smtp.mail.me.com", "port": 587, "security": "starttls",
     "two_step_url": "https://account.apple.com", "app_password_url": "https://account.apple.com",
     "note": "In Sign-In and Security, choose App-Specific Passwords."},
    {"key": "custom", "label": "Other provider", "host": "", "port": 587, "security": "starttls",
     "two_step_url": None, "app_password_url": None,
     "note": "Ask your provider for its SMTP server, port and whether it uses an app password."},
]


def redirect_uri(provider: str) -> str:
    s = get_settings()
    return f"{s.api_base_url}{s.api_prefix}/mail-accounts/oauth/{provider}/callback"


def _step(text: str, url: str | None = None) -> dict[str, str | None]:
    return {"text": text, "url": url}


def guide() -> dict[str, Any]:
    return {
        "recommended": "smtp",
        "smtp": {
            "title": "App password (easiest)",
            "summary": "Works for Gmail, Yahoo, Zoho, iCloud and most providers. Not available for Outlook.com — "
                       "Microsoft turned password sign-in off, so use “Outlook / Microsoft 365” instead.",
            "steps": [
                _step("Turn on 2-step verification for your email account."),
                _step("Create an app password for “RolePilot” and copy it."),
                _step("Choose your provider below, enter your email address and paste the app password."),
                _step("Press Test and save — RolePilot signs in to check it works. Nothing is sent."),
            ],
            "presets": SMTP_PRESETS,
        },
        "gmail": {
            "title": "Gmail with your own Google Cloud app",
            "summary": "For Gmail or Google Workspace when you prefer not to use an app password.",
            "redirect_uri": redirect_uri("gmail"),
            "scopes": GMAIL_SCOPES,
            "steps": [
                _step("Create a Google Cloud project.", "https://console.cloud.google.com/projectcreate"),
                _step("Enable the Gmail API.", "https://console.cloud.google.com/apis/library/gmail.googleapis.com"),
                _step("Set up branding: an app name and your support email.",
                      "https://console.cloud.google.com/auth/branding"),
                _step("Audience: choose External, then Publish app (In production). Left in Testing, Google signs "
                      "you out every 7 days. Workspace users can choose Internal instead.",
                      "https://console.cloud.google.com/auth/audience"),
                _step("Data access: add only the scope https://www.googleapis.com/auth/gmail.send (plus openid and "
                      "email, which let RolePilot read your address).", "https://console.cloud.google.com/auth/scopes"),
                _step("Clients: create an OAuth client of type Web application and paste the redirect URI below.",
                      "https://console.cloud.google.com/auth/clients"),
                _step("Copy the Client ID and Client secret into RolePilot, save, then Connect. Google will warn the "
                      "app is unverified — it's your own app, so continue."),
            ],
        },
        "microsoft": {
            "title": "Outlook / Microsoft 365 with your own Microsoft Entra app",
            "summary": "The only way to send from Outlook.com, Hotmail, Live or Microsoft 365.",
            "redirect_uri": redirect_uri("microsoft"),
            "scopes": MICROSOFT_SCOPES,
            "steps": [
                _step("No Microsoft Entra tenant yet (personal Outlook.com)? Create a free Azure account first.",
                      "https://azure.microsoft.com/free"),
                _step("Open App registrations and choose New registration.",
                      "https://entra.microsoft.com/#view/Microsoft_AAD_RegisteredApps/ApplicationsListBlade"),
                _step("Supported account types: “Any organizational directory and personal Microsoft accounts”. "
                      "Redirect URI: platform Web, paste the URI below."),
                _step("API permissions → Microsoft Graph → Delegated: add Mail.Send, User.Read and offline_access."),
                _step("Certificates & secrets → New client secret. Copy its Value straight away — it's shown once. "
                      "Note when it expires."),
                _step("Copy the Application (client) ID from Overview, paste both into RolePilot, save, then Connect."),
            ],
        },
    }
