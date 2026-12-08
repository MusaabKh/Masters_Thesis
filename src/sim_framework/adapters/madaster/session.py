import os
import socket
import subprocess
import time

from ...paths import PROJECT_ROOT

PROFILE_DIR = os.path.join(PROJECT_ROOT, ".chrome_profile")
MADASTER_URL = "https://platform.madaster.com/"
CDP_PORT = 9871
_CHROME_CANDIDATES = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
]


def _cdp_up():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        return s.connect_ex(("127.0.0.1", CDP_PORT)) == 0


def start_chrome():
    # True if we started Chrome, False if it was already up
    if _cdp_up():
        return False
    for exe in _CHROME_CANDIDATES:
        if os.path.exists(exe):
            break
    else:
        raise FileNotFoundError("can't find Chrome")
    args = [exe, "--remote-debugging-port=%d" % CDP_PORT,
            "--remote-allow-origins=*",  # needed since Chrome 111
            "--user-data-dir=%s" % PROFILE_DIR,
            "--no-first-run", "--no-default-browser-check", "--start-maximized", MADASTER_URL]
    subprocess.Popen(args, creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                     close_fds=True)
    for _ in range(60):  # up to ~12 s
        if _cdp_up():
            break
        time.sleep(0.2)
    return True


def connect(p):
    if not _cdp_up():
        raise RuntimeError("No Chrome on the debug port. Run `python -m "
                           "sim_framework.adapters.madaster.session` first.")
    browser = p.chromium.connect_over_cdp("http://127.0.0.1:%d" % CDP_PORT)
    ctx = browser.contexts[0]
    tabs = [pg for pg in ctx.pages if 'madaster.com' in pg.url]
    if tabs:
        page = tabs[-1]  # newest madaster tab
    else:
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
    return browser, ctx, page


if __name__ == "__main__":
    print("Opened Chrome." if start_chrome() else "Chrome is already running.")
    print("Log in to Madaster in that window and open a building. Keep Chrome open")
    print("while the experiment scripts run; they attach to it.")
