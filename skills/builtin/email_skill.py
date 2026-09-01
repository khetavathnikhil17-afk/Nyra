"""
Email Skill — Wraps existing send_email tool.

Sends emails via Gmail SMTP.
"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

from skills.base import BaseSkill
from skills.context import SkillContext
from skills.interfaces import (
    InputType,
    OutputType,
    PermissionLevel,
    SkillCategory,
    SkillMetadata,
    SkillParameter,
    SkillOutput,
    RetryPolicy,
    RetryStrategy,
)
from skills.result import SkillResult


class EmailSkill(BaseSkill):
    """
    Send email messages via Gmail.

    Wraps the existing send_email tool without modifying it.
    Requires GMAIL_USER and GMAIL_APP_PASSWORD environment variables.
    """

    @property
    def metadata(self) -> SkillMetadata:
        return SkillMetadata(
            id="email",
            name="Email",
            description="Send email messages via Gmail SMTP",
            category=SkillCategory.COMMUNICATION,
            version="1.0.0",
            required_permissions=[PermissionLevel.AUTHENTICATED],
            supported_inputs=[
                SkillParameter(
                    name="to_email",
                    type=InputType.STRING,
                    description="Recipient email address",
                    required=True,
                ),
                SkillParameter(
                    name="subject",
                    type=InputType.STRING,
                    description="Email subject line",
                    required=True,
                ),
                SkillParameter(
                    name="message",
                    type=InputType.STRING,
                    description="Email body content",
                    required=True,
                ),
                SkillParameter(
                    name="cc_email",
                    type=InputType.STRING,
                    description="CC email address (optional)",
                    required=False,
                    default=None,
                ),
            ],
            supported_outputs=[
                SkillOutput(
                    name="status",
                    type=OutputType.TEXT,
                    description="Email delivery status",
                ),
            ],
            timeout_ms=30000.0,
            retry_policy=RetryPolicy(
                strategy=RetryStrategy.FIXED,
                max_retries=1,
                base_delay_ms=2000.0,
            ),
            tags=["email", "send", "gmail", "message", "communicate", "mail"],
        )

    async def _execute(
        self,
        params: Dict[str, Any],
        context: SkillContext,
    ) -> Any:
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        gmail_user = os.getenv("GMAIL_USER")
        gmail_password = os.getenv("GMAIL_APP_PASSWORD")

        if not gmail_user or not gmail_password:
            return "Error: Gmail credentials not configured (GMAIL_USER, GMAIL_APP_PASSWORD)"

        to_email = params["to_email"]
        subject = params["subject"]
        message = params["message"]
        cc_email = params.get("cc_email")

        msg = MIMEMultipart()
        msg["From"] = gmail_user
        msg["To"] = to_email
        msg["Subject"] = subject
        if cc_email:
            msg["Cc"] = cc_email
        msg.attach(MIMEText(message, "plain"))

        recipients = [to_email]
        if cc_email:
            recipients.append(cc_email)

        try:
            server = smtplib.SMTP("smtp.gmail.com", 587)
            server.starttls()
            server.login(gmail_user, gmail_password)
            server.sendmail(gmail_user, recipients, msg.as_string())
            server.quit()
            return f"Email sent successfully to {to_email}"
        except Exception as e:
            return f"Failed to send email: {e}"

    async def validate_params(self, params: Dict[str, Any]) -> bool:
        to_email = params.get("to_email", "")
        subject = params.get("subject", "")
        message = params.get("message", "")
        return (
            isinstance(to_email, str)
            and "@" in to_email
            and isinstance(subject, str)
            and len(subject.strip()) > 0
            and isinstance(message, str)
            and len(message.strip()) > 0
        )

    async def health_check(self) -> bool:
        """Check if Gmail credentials are configured."""
        return bool(os.getenv("GMAIL_USER") and os.getenv("GMAIL_APP_PASSWORD"))
