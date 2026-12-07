import re
import xml.etree.ElementTree as ET
from urllib.parse import quote

import requests
from flask import current_app


class TelephonyError(Exception):
    pass


_XSI_NAMESPACE = "http://schema.broadsoft.com/xsi"
_DESTINATION_RE = re.compile(r"\+?[0-9() .-]{2,31}\Z")


def validate_destination(destination: str) -> bool:
    return (
        bool(_DESTINATION_RE.fullmatch(destination))
        and any(character in "0123456789" for character in destination)
    )


def _endpoint() -> tuple[str, tuple[str, str], float]:
    base_url = current_app.config.get("XSI_BASE_URL")
    username = current_app.config.get("XSI_USER")
    password = current_app.config.get("XSI_PASSWORD")
    user_id = current_app.config.get("XSI_USER_ID")
    timeout = current_app.config.get("XSI_TIMEOUT_SECONDS")

    if not all((base_url, username, password, user_id)):
        raise TelephonyError(
            "De telefoniekoppeling is nog niet geconfigureerd."
        )

    url = f"{base_url.rstrip('/')}/{quote(user_id, safe='')}"
    return url, (username, password), timeout


def get_forward_destination() -> str:
    url, auth, timeout = _endpoint()
    try:
        response = requests.get(
            f"{url}/services/VoiceMessaging/Greetings",
            auth=auth,
            timeout=timeout,
            verify=True,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise TelephonyError(
            "De huidige doorschakelbestemming kon niet worden opgehaald."
        ) from exc

    try:
        root = ET.fromstring(response.content)
    except ET.ParseError as exc:
        raise TelephonyError(
            "De provider gaf een ongeldig statusantwoord terug."
        ) from exc

    for element in root.iter():
        if element.tag.rsplit("}", 1)[-1] == "greetingOnlyForwardDestination":
            return (element.text or "").strip()

    raise TelephonyError(
        "De doorschakelbestemming ontbreekt in het antwoord van de provider."
    )


def set_forward_destination(destination: str) -> None:
    url, auth, timeout = _endpoint()
    root = ET.Element(f"{{{_XSI_NAMESPACE}}}VoiceMessagingGreetings")
    destination_element = ET.SubElement(
        root, f"{{{_XSI_NAMESPACE}}}greetingOnlyForwardDestination"
    )
    destination_element.text = destination
    body = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    try:
        response = requests.put(
            f"{url}/services/VoiceMessaging/Greetings",
            auth=auth,
            data=body,
            headers={"Content-Type": "application/xml; charset=utf-8"},
            timeout=timeout,
            verify=True,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise TelephonyError(
            "De doorschakelbestemming kon niet worden aangepast."
        ) from exc
