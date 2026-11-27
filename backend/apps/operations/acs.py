"""
GenieACS (TR-069) integration for Zynet-managed home routers.
Set GENIEACS_URL (e.g. http://acs.internal:7557) to enable; otherwise changes are queued for staff.
Parameter paths follow TR-098 (InternetGatewayDevice); TR-181 routers use Device.WiFi.* instead.
"""
import logging
import os

import requests

log = logging.getLogger(__name__)


def push_wifi_settings(req, password=None):
    url = os.environ.get("GENIEACS_URL")
    if not url:
        log.info("ACS not configured; Wi-Fi change %s queued for staff", req.pk)
        return False
    params = []
    base = "InternetGatewayDevice.LANDevice.1.WLANConfiguration.1."
    if req.ssid:
        params.append([base + "SSID", req.ssid, "xsd:string"])
    if password:
        params.append([base + "PreSharedKey.1.KeyPassphrase", password, "xsd:string"])
    if req.guest_enabled is not None:
        params.append(["InternetGatewayDevice.LANDevice.1.WLANConfiguration.2.Enable", req.guest_enabled, "xsd:boolean"])
    try:
        r = requests.post(f"{url}/devices/{req.device.serial}/tasks?connection_request",
                          json={"name": "setParameterValues", "parameterValues": params}, timeout=20)
        r.raise_for_status()
        req.status = "applied"
    except requests.RequestException:
        log.exception("ACS push failed")
        req.status = "failed"
    req.save(update_fields=["status"])
    return req.status == "applied"
