"""
Network control. The billing code only calls these functions; which backend runs is set in
settings.RADIUS_BACKEND, so the lab, production and tests can each use a different one.

Milestone 2 connects FreeRadiusSQLBackend to a real FreeRADIUS database and sends CoA/Disconnect
messages to MikroTik over the management VPN.
"""
import logging
import subprocess

from django.conf import settings
from django.db import connections
from django.utils.module_loading import import_string

from .models import RadiusAction

log = logging.getLogger(__name__)


class LoggingRadiusBackend:
    """Development/test backend: records what would be sent, touches no real network."""

    def _record(self, username, action, payload):
        RadiusAction.objects.create(username=username, action=action, payload=payload)
        log.info("RADIUS %s %s %s", action, username, payload)

    def upsert_user(self, username, password, rate_limit, expires_at, kind="pppoe", address_list="",
                    data_limit_mb=None, lock_mac=""):
        self._record(username, "upsert", {"rate_limit": rate_limit, "expires_at": expires_at.isoformat(),
                                          "kind": kind, "address_list": address_list,
                                          "data_limit_mb": data_limit_mb, "lock_mac": lock_mac})

    def disable_user(self, username):
        self._record(username, "disable", {})

    def change_speed(self, username, rate_limit):
        self._record(username, "coa", {"rate_limit": rate_limit})

    def disconnect(self, username):
        self._record(username, "disconnect", {})


class FreeRadiusSQLBackend(LoggingRadiusBackend):
    """
    Writes FreeRADIUS's standard radcheck/radreply tables in the database alias "radius",
    and uses radclient (installed with FreeRADIUS) for CoA and Disconnect.
    """

    alias = "radius"

    def _exec(self, sql, params):
        with connections[self.alias].cursor() as cur:
            cur.execute(sql, params)

    def upsert_user(self, username, password, rate_limit, expires_at, kind="pppoe", address_list="",
                    data_limit_mb=None, lock_mac=""):
        self._exec("DELETE FROM radcheck WHERE username=%s", [username])
        self._exec("DELETE FROM radreply WHERE username=%s", [username])
        self._exec(
            "INSERT INTO radcheck (username, attribute, op, value) VALUES (%s,'Cleartext-Password',':=',%s)",
            [username, password],
        )
        self._exec(
            "INSERT INTO radcheck (username, attribute, op, value) VALUES (%s,'Expiration',':=',%s)",
            [username, expires_at.strftime("%d %b %Y %H:%M:%S")],
        )
        self._exec(
            "INSERT INTO radreply (username, attribute, op, value) VALUES (%s,'Mikrotik-Rate-Limit',':=',%s)",
            [username, rate_limit],
        )
        if address_list:  # e.g. "safe-browsing": the router sends this user's DNS to a family-safe resolver
            self._exec(
                "INSERT INTO radreply (username, attribute, op, value) VALUES (%s,'Mikrotik-Address-List',':=',%s)",
                [username, address_list],
            )
        if kind == "hotspot":
            # One device at a time, and only the device that first used the code.
            self._exec("INSERT INTO radcheck (username, attribute, op, value) VALUES (%s,'Simultaneous-Use',':=','1')", [username])
            if lock_mac:
                self._exec("INSERT INTO radcheck (username, attribute, op, value) VALUES (%s,'Calling-Station-Id','==',%s)",
                           [username, lock_mac.upper()])
        if data_limit_mb:
            # MikroTik cuts the session when this many bytes (down + up) have been used.
            total = int(data_limit_mb) * 1_048_576
            self._exec("INSERT INTO radreply (username, attribute, op, value) VALUES (%s,'Mikrotik-Total-Limit',':=',%s)",
                       [username, str(total % 4_294_967_296)])
            self._exec("INSERT INTO radreply (username, attribute, op, value) VALUES (%s,'Mikrotik-Total-Limit-Gigawords',':=',%s)",
                       [username, str(total // 4_294_967_296)])
        super().upsert_user(username, "***", rate_limit, expires_at, kind, address_list, data_limit_mb, lock_mac)

    def disable_user(self, username):
        self._exec(
            "INSERT INTO radcheck (username, attribute, op, value) VALUES (%s,'Auth-Type',':=','Reject')",
            [username],
        )
        super().disable_user(username)
        self.disconnect(username)

    def _radclient(self, packet_type, attrs):
        nas = getattr(settings, "RADIUS_NAS", {})
        target = f"{nas.get('host', '10.10.0.1')}:{nas.get('coa_port', 3799)}"
        body = "\n".join(f'{k} = "{v}"' for k, v in attrs.items())
        subprocess.run(
            ["radclient", "-x", target, packet_type, nas.get("secret", "")],
            input=body, text=True, check=True, timeout=10, capture_output=True,
        )

    def change_speed(self, username, rate_limit):
        self._exec("UPDATE radreply SET value=%s WHERE username=%s AND attribute='Mikrotik-Rate-Limit'", [rate_limit, username])
        self._radclient("coa", {"User-Name": username, "Mikrotik-Rate-Limit": rate_limit})
        super().change_speed(username, rate_limit)

    def disconnect(self, username):
        self._radclient("disconnect", {"User-Name": username})
        super().disconnect(username)


def backend():
    return import_string(settings.RADIUS_BACKEND)()
