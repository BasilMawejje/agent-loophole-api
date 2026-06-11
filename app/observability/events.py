from email import message
from typing import TypedDict, Literal


class AlertEvent(TypedDict):
    type: Literal["slack_alert"]
    message: str
    level: Literal["info", "warning", "error"]
    context: dict
