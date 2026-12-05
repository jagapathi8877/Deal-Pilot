import logging
import re


def redact_contact(text):
    text = re.sub(r"(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b", "[email]", text)
    text = re.sub(r"(?i)\b(?:phone|mobile|whatsapp)(?:\s+number)?\s*[:=]\s*\+?[\d() -]{8,20}", "[phone]", text)
    return re.sub(r"(?<!\w)\+[1-9][0-9]{9,14}(?!\w)", "[private number]", text)


class RedactedFormatter(logging.Formatter):
    def format(self, record):
        message = super().format(record)
        message = re.sub(r"(?i)(https?://api\.telegram\.org/bot)[^/\s]+", r"\1[redacted]", message)
        message = re.sub(r"(?i)(postgres(?:ql)?://)[^\s]+", r"\1[redacted]", message)
        message = re.sub(r"(?i)(bearer|token)\s+[A-Za-z0-9._\-]{20,}", r"\1 [redacted]", message)
        message = re.sub(r"(?i)\bpassword\s*=\s*(?:'[^']*'|[^\s]+)", "password=[redacted]", message)
        return redact_contact(message)


def configure():
    handler = logging.StreamHandler()
    handler.setFormatter(RedactedFormatter("%(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
