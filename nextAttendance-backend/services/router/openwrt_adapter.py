import os, subprocess, shlex

ROUTER_PY = "python"
SET_WIFI_PATH = os.path.join(os.path.dirname(__file__), "set_wifi.py")
DRY_RUN = True   # flip to False to actually run set_wifi.py on your OpenWRT box

def apply_open_ap(ssid: str, pin: str):
    """
    Apply an open SSID (or your script can interpret --pin to set a 4-digit session code).
    We still keep Wi-Fi 'open' by default; the PIN is for the app/Pi display & validation.
    If your OpenWRT script supports setting a WPA key from a 4-digit PIN, handle it there.
    """
    if DRY_RUN:
        return {"ok": True, "dry_run": True, "ssid": ssid, "pin": pin}
    cmd = f'{ROUTER_PY} {shlex.quote(SET_WIFI_PATH)} --mode open --ssid "{ssid}" --pin {shlex.quote(pin)}'
    out = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=35)
    return {"ok": out.returncode == 0, "stdout": out.stdout, "stderr": out.stderr, "ssid": ssid, "pin": pin}

def discard_ap():
    if DRY_RUN:
        return {"ok": True, "dry_run": True}
    cmd = f'{ROUTER_PY} {shlex.quote(SET_WIFI_PATH)} --mode off'
    out = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=35)
    return {"ok": out.returncode == 0, "stdout": out.stdout, "stderr": out.stderr}
