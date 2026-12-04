"""Read-only client for TP-Link's Tapo cloud (blocking; call from an executor).

Login: V2 account API, HMAC-signed like the Tapo Android app (piekstra/tplink-cloud-api, GPL-3.0).
Data: the IoT app server's device list (/v1/things) and last reported states (/v1/things/shadows)
(Aulig/solaredge-tplink-control). Only GET requests after login: never changes a device. Unofficial API.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import ssl
import urllib.error
import urllib.parse
import urllib.request
import uuid

AK, SK = "4d11b6b9d5ea4d19a829adbb9714b057", "6ed7d97f3e73467f8a5bab90b577ba4c"  # Tapo app keys (identify the app)
APP, VER, HOST = "TP-Link_Tapo_Android", "3.4.451", "https://n-wap.i.tplinkcloud.com"
CA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tapo_cloud_ca.pem")


class CloudError(Exception):
    """Cloud unreachable or unexpected answer."""


class AuthError(CloudError):
    """Wrong credentials or account locked."""


class MfaRequired(CloudError):
    """TP-Link emailed a verification code."""


def b64(s: str | None) -> str:
    try:
        return base64.b64decode(s).decode()
    except Exception:  # noqa: BLE001 - names may be plain text
        return s or ""


class TapoCloud:
    """state: dict persisted by the caller (term, host, token, refresh, iot)."""

    def __init__(self, username: str, password: str, state: dict | None = None) -> None:
        self._user, self._pw = username, password
        self.state = dict(state or {})
        self.state.setdefault("term", str(uuid.uuid4()))
        self._ctx = None

    def _context(self) -> ssl.SSLContext:
        if self._ctx is None:
            self._ctx = ssl.create_default_context(cafile=CA)
        return self._ctx

    def _open(self, req: urllib.request.Request):
        try:
            with urllib.request.urlopen(req, context=self._context(), timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise
            raise CloudError(f"HTTP {e.code}") from None
        except (urllib.error.URLError, OSError, ValueError) as e:
            raise CloudError(type(e).__name__) from None

    def _post(self, base: str, path: str, body: dict, token: str | None = None) -> dict:
        data = json.dumps(body)
        md5 = base64.b64encode(hashlib.md5(data.encode()).digest()).decode()
        nonce = str(uuid.uuid4())
        sig = hmac.new(SK.encode(), f"{md5}\n9999999999\n{nonce}\n{path}".encode(), hashlib.sha1).hexdigest()
        q = {"appName": APP, "appVer": VER, "netType": "wifi", "termID": self.state["term"], "ospf": "Android 14",
             "brand": "TPLINK", "locale": "en_US", "model": "Pixel", "termName": "Pixel", "termMeta": "Pixel"}
        if token:
            q["token"] = token
        return self._open(urllib.request.Request(
            f"{base}{path}?{urllib.parse.urlencode(q)}", data=data.encode(), method="POST", headers={
                "Content-Type": "application/json;charset=UTF-8", "Content-MD5": md5,
                "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 14; Pixel Build/UP1A)",
                "X-Authorization": f"Timestamp=9999999999, Nonce={nonce}, AccessKey={AK}, Signature={sig}"}))

    def login(self, mfa_code: str | None = None) -> None:
        r = self._post(HOST, "/api/v2/account/getAccountStatusAndUrl", {"appType": APP, "cloudUserName": self._user})
        self.state["host"] = (r.get("result") or {}).get("appServerUrl") or HOST
        if mfa_code:
            r = self._post(self.state["host"], "/api/v2/account/checkMFACodeAndLogin", {
                "appType": APP, "cloudPassword": self._pw, "cloudUserName": self._user,
                "code": mfa_code, "terminalUUID": self.state["term"]})
        else:
            r = self._post(self.state["host"], "/api/v2/account/login", {
                "appType": APP, "appVersion": VER, "cloudPassword": self._pw, "cloudUserName": self._user,
                "platform": "Android", "refreshTokenNeeded": True, "supportBindAccount": False,
                "terminalUUID": self.state["term"], "terminalName": "Pixel", "terminalMeta": "Pixel"})
        code = r.get("error_code")
        if code == -20677:
            raise MfaRequired("verification code required")
        if code in (-20601, -20675):
            raise AuthError(r.get("msg") or "authentication failed")
        if code != 0:
            raise CloudError(f"login error {code}")
        self.state["token"] = r["result"]["token"]
        self.state["refresh"] = r["result"].get("refreshToken")

    def _refresh(self) -> bool:
        if not self.state.get("refresh") or not self.state.get("host"):
            return False
        r = self._post(self.state["host"], "/api/v2/account/refreshToken", {
            "appType": APP, "refreshToken": self.state["refresh"], "terminalUUID": self.state["term"]})
        if r.get("error_code") != 0:
            return False
        self.state["token"] = r["result"]["token"]
        self.state["refresh"] = r["result"].get("refreshToken", self.state["refresh"])
        return True

    def _get(self, path: str) -> dict:
        if not self.state.get("token"):
            self.login()
        if not self.state.get("iot"):
            self.state["iot"] = self._open(urllib.request.Request(
                "https://app-server.iot.i.tplinknbu.com/v1/server-info", headers={"app-cid": "app:x:x"}))["appServerUrl"]
        for attempt in (1, 2):
            req = urllib.request.Request(self.state["iot"] + path, headers={
                "app-cid": "app:x:x", "Authorization": f"ut|{self.state['token']}"})
            try:
                body = self._open(req)
                if body.get("error_code") not in (-20651, -20655, -20675):
                    return body
            except urllib.error.HTTPError as e:
                if attempt == 2:
                    raise CloudError(f"HTTP {e.code}") from None
            if attempt == 1 and not self._refresh():
                self.login()
        raise CloudError("token rejected")

    def things(self) -> list[dict]:
        out, page = [], 0
        while True:
            r = self._get(f"/v1/things?page={page}&pageSize=50")
            out += r.get("data", [])
            if len(out) >= r.get("total", 0) or not r.get("data"):
                return out
            page += 1

    def shadows(self, thing_names: list[str]) -> dict[str, dict]:
        if not thing_names:
            return {}
        q = urllib.parse.urlencode({"thingNames": ",".join(thing_names)})
        return {s["thingName"]: s.get("state", {}).get("reported", {})
                for s in self._get(f"/v1/things/shadows?{q}").get("shadows", [])}
