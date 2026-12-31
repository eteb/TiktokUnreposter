from __future__ import annotations

import ctypes
import math
import os
import random
import re
import shutil
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Iterator

try:
    import requests
except ImportError:
    print("First run: installing the 'requests' package...")
    subprocess.run([sys.executable, "-m", "pip", "install", "requests"])
    import requests

BLUE = "\033[38;5;39m"
GREY = "\033[90m"
GREEN = "\033[92m"
RED = "\033[91m"
BOLD = "\033[1m"
RESET = "\033[0m"

BLUE_WHALE = {"B": 33, "w": 153, "d": 25, "e": 16}
WHITE_WHALE = {"B": 255, "w": 250, "d": 244, "e": 16}

CANVAS_W, CANVAS_H = 32, 15
PIX_H = CANVAS_H * 2
CX, CY = (CANVAS_W - 1) / 2, (PIX_H - 1) / 2
RING_R = 14.3
WHALE_ARC = math.radians(172)
REPO = "https://github.com/eteb/TiktokUnreposter"
TITLE = "Tiktok Unrepost Bot - Made by: Annis / eteb"
FPS = 12
TURN_SECONDS = 6.0

_ANSI = re.compile(r"\033\[[0-9;?]*[A-Za-z]")


def strip_ansi(s: str) -> str:
    return _ANSI.sub("", s)


def clip(s: str, width: int) -> str:
    if len(strip_ansi(s)) <= width:
        return s
    out, left = "", width - 1
    for part in re.split(f"({_ANSI.pattern})", s):
        if _ANSI.fullmatch(part):
            out += part
        else:
            out += part[:left]
            left -= len(part[:left])
    return out + "…" + RESET


def bar(n: int, total: int, width: int = 24) -> str:
    full = width * n // total if total else width
    return f"{BLUE}{'━' * full}{GREY}{'━' * (width - full)}{RESET}"


def duration(seconds: float) -> str:
    return f"{seconds:.0f} sec" if seconds < 60 else f"{seconds / 60:.0f} min"


def _enable_vt() -> bool:
    if os.name != "nt":
        return True
    try:
        k32 = ctypes.windll.kernel32
        h = k32.GetStdHandle(-12)
        mode = ctypes.c_uint32()
        if not k32.GetConsoleMode(h, ctypes.byref(mode)):
            return False
        return bool(k32.SetConsoleMode(h, mode.value | 0x0004))
    except Exception:
        return False


def whale_pixel(r: float, back: float) -> str | None:
    u = back / WHALE_ARC
    if not 0 <= u <= 1:
        return None
    v = r - (6.6 + 3.0 * u)
    if u > 0.84:
        f = (u - 0.84) / 0.16
        return "B" if 3.6 * f - 1.9 <= abs(v) <= 0.9 + 2.9 * f else None
    if u < 0.3:
        half = 4.9 * math.sqrt(1 - ((0.3 - u) / 0.3) ** 2)
    else:
        half = 4.9 - 3.9 * ((u - 0.3) / 0.54) ** 0.9
    if abs(v) > half:
        return None
    if 0.36 < u < 0.46 and v < -0.8:
        return "d"
    if u < 0.2 and -2.0 < v <= -1.0:
        return "d"
    return "w" if v < -0.45 * half and u < 0.7 else "B"


def render_canvas(theta: float) -> list[str]:
    grid: list[list[int | None]] = [[None] * CANVAS_W for _ in range(PIX_H)]
    whales = [(theta, BLUE_WHALE), (theta + math.pi, WHITE_WHALE)]
    for y in range(PIX_H):
        for x in range(CANVAS_W):
            dx, dy = x - CX, y - CY
            r, a = math.hypot(dx, dy), math.atan2(dy, dx)
            if abs(r - RING_R) < 0.5:
                grid[y][x] = (BLUE_WHALE if dx < 0 else WHITE_WHALE)["d"]
                continue
            for nose, pal in whales:
                c = whale_pixel(r, (nose - a) % (2 * math.pi))
                if c:
                    grid[y][x] = pal[c]
    for nose, pal in whales:
        a = nose - 0.21 * WHALE_ARC
        grid[round(CY + 8.3 * math.sin(a))][round(CX + 8.3 * math.cos(a))] = pal["e"]

    lines = []
    for top, bottom in zip(grid[::2], grid[1::2]):
        out = []
        for t, b in zip(top, bottom):
            if t is None and b is None:
                out.append(" ")
            elif b is None:
                out.append(f"\033[38;5;{t}m▀{RESET}")
            elif t is None:
                out.append(f"\033[38;5;{b}m▄{RESET}")
            else:
                out.append(f"\033[38;5;{t};48;5;{b}m▀{RESET}")
        lines.append("".join(out))
    return lines


class WhaleUI:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled and sys.stderr.isatty() and _enable_vt()
        self.lines: deque[str] = deque(maxlen=500)
        self.status = ""
        self.removed = 0
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._t0 = time.time()

    def start(self) -> "WhaleUI":
        if self.enabled:
            sys.stderr.write("\033[?1049h\033[?25l")
            sys.stderr.flush()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        return self

    def stop(self) -> None:
        if self.enabled and self._thread:
            self._stop.set()
            self._thread.join(timeout=2)
            sys.stderr.write("\033[?25h\033[?1049l")
            sys.stderr.flush()
            with self._lock:
                tail = list(self.lines)[-15:]
            for ln in tail:
                print(ln, file=sys.stderr)
            self._thread = None

    def log(self, msg: str, color: str = "") -> None:
        line = f"{color}{msg}{RESET}" if color else msg
        with self._lock:
            self.lines.append(line)
        if not self.enabled:
            print(strip_ansi(line), file=sys.stderr, flush=True)

    def info(self, msg: str) -> None:
        self.log(f"  {BLUE}•{RESET} {GREY}{msg}{RESET}")

    def unreposted(self, vid: str, url: str) -> None:
        self.removed += 1
        handle = url.split("/")[3] if url else "(unknown)"
        self.log(f"  {GREEN}✓{RESET} {GREY}{self.removed:>4}{RESET}  {BLUE}{handle:<25}{RESET}  {GREY}{url or vid}{RESET}")

    def failed(self, vid: str, why: str) -> None:
        self.log(f"  ✗ fail  {vid:<25}  {why}", RED)

    def __enter__(self) -> "WhaleUI":
        return self.start()

    def __exit__(self, *exc) -> None:
        self.stop()

    def frame(self, cols: int, rows: int) -> str:
        theta = 2 * math.pi * ((time.time() - self._t0) / TURN_SECONDS)
        pad = " " * max(0, (cols - CANVAS_W) // 2)
        title = f"{BOLD}{TITLE}{RESET}"
        tpad = " " * max(0, (cols - len(strip_ansi(title))) // 2)
        out = [tpad + title]
        out += [pad + ln for ln in render_canvas(theta)]
        st = clip(self.status, cols - 1)
        out += ["", " " * ((cols - len(strip_ansi(st))) // 2) + st + RESET]
        out.append(GREY + "─" * (cols - 1) + RESET)
        room = max(1, rows - len(out) - 1)
        with self._lock:
            tail = list(self.lines)[-room:]
        for ln in tail:
            out.append(clip(ln, cols - 1))
        buf = "\033[H" + "".join(l + "\033[K\n" for l in out)
        return buf.rstrip("\n") + "\033[J"

    def _run(self) -> None:
        while not self._stop.is_set():
            size = shutil.get_terminal_size((100, 30))
            try:
                sys.stderr.write(self.frame(size.columns, size.lines))
                sys.stderr.flush()
            except Exception:
                pass
            self._stop.wait(1 / FPS)


HERE = Path(__file__).resolve().parent
BASE = "https://www.tiktok.com"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36")

LIST_DELAY = 1.5
DELETE_DELAY = 3.0
MAX_PAGES = 500
MAX_PASSES = 10
MAX_RETRIES = 4

_UI: "WhaleUI | None" = None


def log(*a: Any) -> None:
    if _UI is not None:
        _UI.info(" ".join(str(x) for x in a))
    else:
        print(*a, file=sys.stderr, flush=True)


def load_env(path: Path = HERE / ".env") -> dict[str, str]:
    env: dict[str, str] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("TIKTOK_COOKIE", "TIKTOK_SEC_UID", "TIKTOK_DEVICE_ID"):
        if not env.get(k) and os.environ.get(k):
            env[k] = os.environ[k]
    return env


class AuthError(RuntimeError):
    pass


class TikTokReposts:
    def __init__(self, env: dict[str, str]):
        missing = [k for k in ("TIKTOK_COOKIE", "TIKTOK_SEC_UID") if not env.get(k) or "PASTE_" in env[k]]
        if missing:
            raise AuthError(f"Your .env file is missing: {', '.join(missing)}. See README.md for how to fill it in.")
        self.sec_uid = env["TIKTOK_SEC_UID"]
        self.device_id = env.get("TIKTOK_DEVICE_ID", "")
        self.s = requests.Session()
        self.s.headers.update({
            "User-Agent": UA,
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": BASE + "/",
            "Origin": BASE,
        })
        for part in env["TIKTOK_COOKIE"].split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                self.s.cookies.set(k, v, domain=".tiktok.com")

    def _common(self) -> dict[str, str]:
        p = {
            "aid": "1988", "app_name": "tiktok_web", "app_language": "en",
            "channel": "tiktok_web", "device_platform": "web_pc",
            "browser_name": "Mozilla", "browser_platform": "Win32",
            "browser_language": "en-US", "browser_online": "true",
            "cookie_enabled": "true", "os": "windows", "region": "US",
            "priority_region": "US", "language": "en", "user_is_login": "true",
        }
        if self.device_id:
            p["device_id"] = self.device_id
        return p

    def _request(self, method: str, path: str, params: dict[str, str]) -> dict[str, Any]:
        for attempt in range(MAX_RETRIES + 1):
            r = self.s.request(method, BASE + path, params=params, timeout=30,
                               headers={"Content-Type": "application/x-www-form-urlencoded"}
                               if method == "POST" else None)
            if r.status_code in (401, 403):
                raise AuthError(f"{r.status_code} from {path}: TikTok refused your login. "
                                "Copy a fresh cookie into .env (see README.md)")
            if r.status_code == 429 or r.status_code >= 500:
                ra = r.headers.get("Retry-After")
                wait = float(ra) if ra and ra.isdigit() else 30 * (attempt + 1)
                log(f"HTTP {r.status_code} on {path}, waiting {wait:.0f}s")
                time.sleep(wait)
                continue
            r.raise_for_status()
            if r.headers.get("x-ms-token"):
                self.s.cookies.set("msToken", r.headers["x-ms-token"], domain=".tiktok.com")
            try:
                return r.json()
            except ValueError:
                raise RuntimeError(f"non-JSON answer from {path} (HTTP {r.status_code}, "
                                   f"{len(r.content)} bytes): probably a bot check")
        raise RuntimeError(f"{path}: still rate-limited after {MAX_RETRIES} retries")

    def list_page(self, cursor: str = "0", count: int = 30) -> dict[str, Any]:
        p = self._common() | {"secUid": self.sec_uid, "cursor": cursor, "count": str(count),
                              "coverFormat": "2", "from_page": "user"}
        j = self._request("GET", "/api/repost/item_list/", p)
        if j.get("statusCode", 0) not in (0, None):
            raise RuntimeError(f"repost list error statusCode={j.get('statusCode')} {j.get('statusMsg', '')}")
        return j

    def iter_reposts(self) -> Iterator[dict[str, Any]]:
        cursor, seen, pages, skipped, empty_run = "0", set(), 0, 0, 0
        while pages < MAX_PAGES:
            j = self.list_page(cursor)
            pages += 1
            items = j.get("itemList") or []
            skipped += max(0, 30 - len(items)) if j.get("hasMore") else 0
            for it in items:
                if it.get("id") in seen:
                    continue
                seen.add(it.get("id"))
                yield it
            empty_run = 0 if items else empty_run + 1
            if not j.get("hasMore"):
                break
            if empty_run >= 10:
                log("10 empty pages in a row while hasMore=true; stopping")
                break
            nxt = str(j.get("cursor", ""))
            if not nxt or nxt == cursor:
                log("cursor did not advance; stopping")
                break
            cursor = nxt
            time.sleep(LIST_DELAY)
        else:
            log(f"stopped at MAX_PAGES={MAX_PAGES}; list may be incomplete")
        log(f"Found {len(seen)} repost{'' if len(seen) == 1 else 's'}"
            + (f" ({skipped} more slots were empty, probably deleted or private videos)" if skipped else ""))

    def unrepost(self, item_id: str) -> dict[str, Any]:
        p = self._common() | {"item_id": str(item_id), "from_page": "video"}
        return self._request("POST", "/tiktok/v1/upvote/delete", p)


class DemoReposts(TikTokReposts):
    NAMES = ("sunny.kitchen", "daily_whales", "mikaeats", "retro.pixels", "lofi_corner", "trailnotes",
             "tinyhomelab", "noodle.club", "catsoncouches", "oceanfacts_", "studywithjo", "vanlife.log")

    def __init__(self, count: int = 24):
        self.sec_uid = self.device_id = ""
        self.items = [{"id": str(random.randint(7_300_000_000_000_000_000, 7_590_000_000_000_000_000)),
                       "author": {"uniqueId": random.choice(self.NAMES)}} for _ in range(count)]

    def _request(self, method: str, path: str, params: dict[str, str]) -> dict[str, Any]:
        time.sleep(random.uniform(0.2, 0.5))
        if method == "POST":
            self.items = [i for i in self.items if i["id"] != params["item_id"]]
            return {"status_code": 0}
        return {"itemList": list(self.items), "hasMore": False}


def simplify(it: dict[str, Any]) -> dict[str, Any]:
    a = it.get("author") or {}
    uid = a.get("uniqueId") or ""
    kind = "photo" if it.get("imagePost") else "video"
    return {
        "id": str(it.get("id", "")),
        "author": uid,
        "author_name": a.get("nickname") or "",
        "description": it.get("desc") or "",
        "created_at": it.get("createTime"),
        "url": f"{BASE}/@{uid}/{kind}/{it.get('id')}" if uid else "",
    }


def unrepost_ok(resp: dict[str, Any]) -> bool:
    return resp.get("status_code") == 0


def unrepost_all(api: TikTokReposts, delay: float, limit: int | None,
                 ui: WhaleUI | None = None) -> dict[str, Any]:
    ui = ui or WhaleUI(enabled=False)
    done, failed = [], []
    interrupted = False
    try:
        for pass_no in range(1, MAX_PASSES + 1):
            ui.status = "Reading your reposts..." if pass_no == 1 else "Checking for more reposts..."
            todo = [simplify(i) for i in api.iter_reposts() if str(i["id"]) not in done]
            if limit is not None:
                todo = todo[: max(0, limit - len(done))]
            if not todo:
                break
            log(f"Removing {len(todo)}, one every {delay:g} sec (about {duration(len(todo) * delay)})")
            failed = []

            def show(n: int) -> None:
                parts = [f"{n}/{len(todo)}", f"{duration((len(todo) - n) * delay)} left"]
                if pass_no > 1:
                    parts.insert(0, f"pass {pass_no}")
                if failed:
                    parts.append(f"{len(failed)} failed")
                ui.status = f"{bar(n, len(todo))}  " + "  ·  ".join(parts)

            show(0)
            for n, item in enumerate(todo, 1):
                vid = item["id"]
                resp = api.unrepost(vid)
                if unrepost_ok(resp):
                    done.append(vid)
                    ui.unreposted(vid, item["url"])
                else:
                    failed.append({"id": vid, "url": item["url"], "status_code": resp.get("status_code"),
                                   "status_msg": resp.get("status_msg")})
                    ui.failed(vid, f"{resp.get('status_code')} {resp.get('status_msg')}")
                    if len(failed) >= 5 and len(failed) == n:
                        raise RuntimeError("first 5 unreposts all failed; stopping (rate limit or session problem)")
                show(n)
                time.sleep(delay)
            if limit is not None and len(done) >= limit:
                break
        ui.status = "Checking what is left..."
        remaining = sum(1 for _ in api.iter_reposts())
    except KeyboardInterrupt:
        interrupted, remaining = True, None
        log("Stopped by Ctrl+C")
    ui.status = f"Done: {len(done)} removed, {remaining} left"
    return {"removed": len(done), "removed_ids": done, "failed": failed,
            "remaining": remaining, "interrupted": interrupted}


def clean(api: TikTokReposts, limit: int | None = None) -> None:
    global _UI
    _UI = ui = WhaleUI()
    try:
        with ui:
            res = unrepost_all(api, DELETE_DELAY, limit, ui)
    finally:
        _UI = None
    left = "unknown" if res["remaining"] is None else res["remaining"]
    print(f"\nRemoved: {res['removed']}   Failed: {len(res['failed'])}   Left: {left}")


def remove_reposts() -> None:
    api = TikTokReposts(load_env())
    amount = input("How many reposts to remove? (press Enter for all): ").strip()
    if amount and (not amount.isdecimal() or int(amount) == 0):
        print("Please type a number like 10, or just press Enter.")
        return
    limit = int(amount) if amount else None
    what = "ALL your reposts" if limit is None else f"up to {limit} reposts"
    if input(f"This removes {what} and can't be undone. Type yes to start: ").strip().lower() != "yes":
        print("Cancelled. Nothing was removed.")
        return
    clean(api, limit)


def show_reposts() -> None:
    api = TikTokReposts(load_env())
    print("Reading your reposts...")
    for n, item in enumerate(map(simplify, api.iter_reposts()), 1):
        print(f"{n:>4}  @{item['author']:<25} {item['url'] or item['id']}")


def show_demo() -> None:
    clean(DemoReposts())


def clear() -> None:
    if sys.stdout.isatty() and _enable_vt():
        print("\033[2J\033[3J\033[H", end="", flush=True)


def menu_lines(cols: int, rows: int, note: str = "") -> list[str]:
    inner = 50
    edge = f"{BLUE}│{RESET}"

    def row(text: str = "") -> str:
        return edge + text + " " * (inner - len(strip_ansi(text))) + edge

    def item(key: str, name: str, hint: str) -> str:
        return row(f"   {BLUE}{BOLD}[{key}]{RESET}  {BOLD}{name:<16}{RESET}{GREY}{hint}{RESET}")

    box = [
        f"{BLUE}╭{'─' * inner}╮{RESET}",
        row(f"{BOLD}{TITLE.center(inner)}{RESET}"),
        f"{BLUE}├{'─' * inner}┤{RESET}",
        row(),
        item("1", "Remove reposts", "clean up your profile"),
        item("2", "Show reposts", "just look at the list"),
        item("3", "Demo", "fake, removes nothing"),
        item("4", "Exit", "close the bot"),
        row(),
        f"{BLUE}╰{'─' * inner}╯{RESET}",
    ]
    whales = render_canvas(-0.6) if rows >= CANVAS_H + len(box) + 5 else []
    pad = " " * max(0, (cols - inner - 2) // 2)
    whale_pad = " " * max(0, (cols - CANVAS_W) // 2)
    return ["", *(whale_pad + ln for ln in whales), *(pad + ln for ln in box),
            f"{pad}  {RED}{note}{RESET}" if note else "", f"{pad}  {BLUE}>{RESET} Pick a number: "]


def ask_choice(note: str) -> str:
    clear()
    size = shutil.get_terminal_size((100, 30))
    text = "\n".join(menu_lines(size.columns, size.lines, note))
    if not (sys.stdout.isatty() and _enable_vt()):
        text = strip_ansi(text)
    print(text, end="", flush=True)
    return input().strip()


def show_notice() -> None:
    if os.name == "nt":
        text = f"Made by eteb on GitHub.\n\nIf you paid for this, you got scammed.\n\nGet it free here:\n{REPO}"
        ctypes.windll.user32.MessageBoxW(None, text, "Tiktok Unrepost Bot", 0x30 | 0x40000)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    actions = {"1": remove_reposts, "2": show_reposts, "3": show_demo}
    show_notice()
    note = ""
    while True:
        choice = ask_choice(note)
        note = ""
        if choice == "4":
            clear()
            return
        if choice not in actions:
            note = "Please type 1, 2, 3 or 4."
            continue
        clear()
        try:
            actions[choice]()
        except (requests.RequestException, RuntimeError) as e:
            print(f"\nError: {e}")
        except KeyboardInterrupt:
            print("\nStopped.")
        input("\nPress Enter to go back to the menu...")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        pass
