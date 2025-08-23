# services/router/set_wifi.py
"""
OpenWRT controller used by routes/sessions.py

Env:
  OPENWRT_HOST=192.168.1.1
  OPENWRT_USER=root
  OPENWRT_PASS=******
  ROUTER_DEBUG=1
"""

import os, time, re, logging, paramiko

HOST  = os.getenv("OPENWRT_HOST", "192.168.1.1")
USER  = os.getenv("OPENWRT_USER", "root")
PASS  = os.getenv("OPENWRT_PASS", "")
ROUTER_DEBUG = os.getenv("ROUTER_DEBUG", "0") not in ("", "0", "false", "False")

log = logging.getLogger("router")
if not log.handlers:
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("[router] %(levelname)s: %(message)s"))
    log.addHandler(h)
log.setLevel(logging.DEBUG if ROUTER_DEBUG else logging.INFO)

def _connect():
    log.info(f"Connecting to OpenWRT {USER}@{HOST}:22 pass={'(set)' if PASS else '(empty)'} key=(none) …")
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    ssh.connect(HOST, username=USER, password=PASS, timeout=10)
    try:
        # dump a banner line to prove we connected
        transport = ssh.get_transport()
        if transport:
            banner = transport.remote_version or ""
            if banner:
                log.debug(f"SSH banner: {banner}")
    except Exception:
        pass
    log.info("SSH connected.")
    return ssh

def _run(ssh, cmd: str) -> str:
    if ROUTER_DEBUG: log.debug(f"SSH ▶ {cmd}")
    stdin, stdout, stderr = ssh.exec_command(cmd)
    out = stdout.read().decode("utf-8", "ignore").strip()
    err = stderr.read().decode("utf-8", "ignore").strip()
    if out and ROUTER_DEBUG: log.debug(f"SSH ◀ OUT: {out}")
    if err:
        # Busybox tools often print info to stderr; log but don’t fail unless clearly fatal.
        log.warning(f"SSH ◀ ERR: {err}")
    return out

def _radios(ssh):
    radios = []
    for i in range(0, 4):
        t = _run(ssh, f"uci -q get wireless.radio{i}.type || true").strip()
        if t:
            radios.append(f"radio{i}")
    if radios:
        log.info(f"Radios found: {', '.join(radios)}")
    else:
        log.warning("No radios found via UCI.")
    return radios

def _section_exists(ssh, section: str) -> bool:
    # section: e.g. wireless.default_radio0
    out = _run(ssh, f"uci -q show {section} || true")
    return bool(out.strip())

def _ensure_default_iface(ssh, radio: str) -> str:
    """
    Ensure a named iface section 'default_<radio>' exists and is a wifi-iface.
    Returns the section name (e.g., default_radio0).
    """
    name = f"default_{radio}"
    if not _section_exists(ssh, f"wireless.{name}"):
        newsec = _run(ssh, "uci add wireless wifi-iface").strip()
        if not newsec:
            raise RuntimeError("Failed to add wifi-iface")
        _run(ssh, f"uci rename wireless.{newsec}={name}")
    # minimal base shape
    _run(ssh, f"uci set wireless.{name}.device='{radio}'")
    _run(ssh, f"uci set wireless.{name}.mode='ap'")
    _run(ssh, f"uci set wireless.{name}.network='lan'")
    return name

def _disable_ssid_everywhere(ssh, ssid: str):
    dump = _run(ssh, "uci show wireless")
    for ln in dump.splitlines():
        # wireless.<sec>.ssid='CSE_DAA'
        m = re.match(r"^wireless\.([^.]+)\.ssid='(.*)'$", ln.strip())
        if m and m.group(2) == ssid:
            sec = m.group(1)
            _run(ssh, f"uci set wireless.{sec}.disabled='1'")
    _run(ssh, "uci commit wireless")

def _ssid_visible(ssh, ssid: str) -> bool:
    # Cheaper than parsing JSON on box: grep the ubus blob.
    out = _run(ssh, "ubus call network.wireless status || true")
    return (ssid in out)

def apply_ephemeral_ssid(ssid: str, pin: str | None):
    if not ssid:
        return {"ok": False, "msg": "SSID required"}
    pin = (pin or "").strip()
    wpa2 = len(pin) >= 8
    if not wpa2 and pin:
        log.warning("PIN < 8 chars supplied; using OPEN network (no WPA2).")

    ssh = _connect()
    try:
        # Clean old hard-coded SSID
        _disable_ssid_everywhere(ssh, "CSE_DAA")

        radios = _radios(ssh)
        if not radios:
            return {"ok": False, "msg": "No radios found"}

        log.info(f"Applying SSID='{ssid}' on {len(radios)} radio(s), security={'wpa2' if wpa2 else 'open'} …")

        for r in radios:
            # make sure the device (radio) is enabled
            _run(ssh, f"uci set wireless.{r}.disabled='0'")

            sec = _ensure_default_iface(ssh, r)
            _run(ssh, f"uci set wireless.{sec}.ssid='{ssid}'")
            if wpa2:
                _run(ssh, f"uci set wireless.{sec}.encryption='psk2'")
                _run(ssh, f"uci set wireless.{sec}.key='{pin}'")
            else:
                _run(ssh, f"uci set wireless.{sec}.encryption='none'")
                _run(ssh, f"uci -q delete wireless.{sec}.key || true")
            _run(ssh, f"uci set wireless.{sec}.disabled='0'")

        _run(ssh, "uci commit wireless")
        _run(ssh, "wifi reload || wifi")
        _run(ssh, "/etc/init.d/dnsmasq restart")

        # Wait up to ~25s (5 checks x 5s) for SSID to appear
        for attempt in range(5):
            if _ssid_visible(ssh, ssid):
                log.info(f"SSID '{ssid}' is visible.")
                return {"ok": True, "ssid": ssid, "wpa2": wpa2}
            time.sleep(5)

        return {"ok": False, "msg": f"SSID '{ssid}' not visible after 25s"}

    finally:
        try:
            ssh.close()
        except Exception:
            pass
        log.info("SSH session closed.")

def discard_ephemeral_ssid():
    ssh = _connect()
    try:
        # Disable ALL AP ifaces: both anonymous @wifi-iface[...] and named (e.g., default_radio0)
        dump = _run(ssh, "uci show wireless")
        secs_to_disable = set()

        for ln in dump.splitlines():
            ln = ln.strip()
            # Matches:
            #  - wireless.@wifi-iface[2].mode='ap'
            #  - wireless.default_radio0.mode='ap'
            m = re.match(r"^wireless\.([^.]+)\.mode='ap'$", ln)
            if m:
                secs_to_disable.add(m.group(1))

        for sec in sorted(secs_to_disable):
            _run(ssh, f"uci set wireless.{sec}.disabled='1'")

        # Also make sure any legacy/hard-coded SSID gets disabled if present
        _disable_ssid_everywhere(ssh, "CSE_DAA")

        _run(ssh, "uci commit wireless")
        _run(ssh, "wifi reload || wifi")
        log.info(f"AP interface(s) disabled: {sorted(secs_to_disable)}")
        return {"ok": True}
    finally:
        try:
            ssh.close()
        except Exception:
            pass
        log.info("SSH session closed.")