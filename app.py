import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import streamlit as st

import licensing

if os.name == "nt":
    DEFAULT_DIR = str(Path.home() / "OneDrive" / "Desktop" / "mp 3")
else:
    DEFAULT_DIR = str(Path.home() / "Music")
QUALITIES = {"Best (V0)": "0", "High (192k)": "192", "Standard (128k)": "128"}
LICENSE_FILE = Path(os.environ.get("APPDATA", str(Path.home()))) / "MusicDownloader" / "license.txt"


def _resolve_server_url() -> str:
    env = os.environ.get("LICENSE_SERVER")
    if env:
        return env.rstrip("/")
    base = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent
    cfg = base / "server_url.txt"
    try:
        if cfg.exists():
            val = cfg.read_text(encoding="utf-8").strip()
            if val:
                return val.rstrip("/")
    except OSError:
        pass
    return "https://YOUR-SERVER.onrender.com"


SERVER_URL = _resolve_server_url()
ONLINE = "YOUR-SERVER" not in SERVER_URL and SERVER_URL.startswith("http")


def offline_valid(code: str) -> bool:
    return licensing.validate(code)


def _asset(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


LOGO = _asset("logo.png")


def machine_id() -> str:
    raw = f"{os.environ.get('COMPUTERNAME', '')}|{uuid.getnode()}|{os.environ.get('USERNAME', '')}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def activate_online(code: str) -> dict:
    payload = json.dumps({"code": code, "machine_id": machine_id()}).encode("utf-8")
    req = urllib.request.Request(
        SERVER_URL + "/activate", data=payload,
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        try:
            return json.loads(exc.read())
        except Exception:
            return {"ok": False, "reason": "http_error"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": "network", "detail": str(exc)}


def load_license() -> str:
    try:
        return LICENSE_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def save_license(code: str) -> None:
    try:
        LICENSE_FILE.parent.mkdir(parents=True, exist_ok=True)
        LICENSE_FILE.write_text(code.strip(), encoding="utf-8")
    except OSError:
        pass


def _run(cmd: list[str], timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def sanitize(text: str) -> str:
    text = re.sub(r'[<>:"/\\|?*]', "", text)
    return re.sub(r"\s+", " ", text).strip()[:150]


@st.cache_data(ttl="20m", show_spinner="Searching…")
def search_music(query: str, count: int) -> list[dict]:
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--flat-playlist", "--dump-single-json", "--no-warnings",
        f"ytsearch{count}:{query}",
    ]
    result = _run(cmd)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip().splitlines()[-1] if result.stderr else "Search failed")
    data = json.loads(result.stdout)
    entries = data.get("entries") or []
    out = []
    for e in entries:
        if not e:
            continue
        dur = e.get("duration")
        out.append({
            "title": e.get("title") or "Unknown",
            "uploader": e.get("uploader") or e.get("channel") or "",
            "duration": f"{int(dur // 60)}:{int(dur % 60):02d}" if dur else "",
            "seconds": dur or 0,
            "url": e.get("url") or e.get("webpage_url") or "",
        })
    return out


def download_one(url: str, out_dir: str, quality: str) -> Path:
    out_tmpl = str(Path(out_dir) / "%(title)s.%(ext)s")
    before = set(Path(out_dir).glob("*.mp3"))
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "-x", "--audio-format", "mp3", "--audio-quality", quality,
        "--no-playlist", "--no-warnings", "--quiet", "--no-progress",
        "--retries", "10", "--fragment-retries", "10", "--retry-sleep", "3",
        "-o", out_tmpl, url,
    ]
    _run(cmd, timeout=600)
    new = set(Path(out_dir).glob("*.mp3")) - before
    if new:
        return max(new, key=lambda p: p.stat().st_mtime)
    files = sorted(Path(out_dir).glob("*.mp3"), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else Path()


st.set_page_config(page_title="Magic Music", page_icon=LOGO)

if not st.session_state.get("activated"):
    saved = load_license()
    if saved:
        if ONLINE:
            res = activate_online(saved)
            if res.get("ok"):
                st.session_state["activated"] = True
            elif res.get("reason") == "used_other_device":
                st.session_state["blocked"] = True
        elif offline_valid(saved):
            st.session_state["activated"] = True

if st.session_state.get("blocked"):
    st.title("Magic Music")
    st.error("This code has already been activated on another device.", icon=":material/block:")
    st.stop()

if not st.session_state.get("activated"):
    st.title("Magic Music")
    st.caption("Enter your activation code to continue.")
    with st.form("activate_form", border=False):
        entered = st.text_input("Activation code", key="license_input",
                                placeholder="MUSIC-123456-XXXX-XXXX-XXXXX")
        go = st.form_submit_button("Activate", icon=":material/key:", type="primary", key="activate_btn")
    if go:
        code = entered.strip().upper()
        if ONLINE:
            res = activate_online(code)
            if res.get("ok"):
                save_license(code)
                st.session_state["activated"] = True
                st.rerun()
            elif res.get("reason") == "used_other_device":
                st.error("This code was already used on another device.")
            elif res.get("reason") == "network":
                st.error("Could not reach the activation server. Check your internet and try again.")
            else:
                st.error("Invalid activation code.")
        else:
            if offline_valid(code):
                save_license(code)
                st.session_state["activated"] = True
                st.rerun()
            else:
                st.error("Invalid activation code.")
    st.stop()

st.title("Magic Music")
st.caption("Search by keyword — try “popular pop”, “80s”, “90s”, or “greatest hits”.")

with st.sidebar:
    st.header("Settings")
    out_dir = st.text_input("Download folder", value=DEFAULT_DIR, key="out_dir")
    quality_label = st.selectbox("Audio quality", list(QUALITIES), key="quality")
    quality = QUALITIES[quality_label]
    max_len = st.slider("Max song length (minutes)", min_value=3, max_value=30, value=10, step=1,
                        help="Longer videos (full albums / compilations) are hidden.")
    st.caption("Downloads individual tracks from YouTube and converts each to MP3 via yt-dlp + ffmpeg.")

with st.form("search_form", border=False):
    query = st.text_input(
        "Search", placeholder="e.g. 80s greatest hits", key="query",
        label_visibility="collapsed",
    )
    count = st.slider("Number of results", min_value=5, max_value=100, value=100, step=5)
    submitted = st.form_submit_button("Search", icon=":material/search:", type="primary", key="search_submit")

if submitted:
    if not query.strip():
        st.warning("Enter a search term first.")
    else:
        try:
            st.session_state["results"] = search_music(query.strip(), count)
            st.session_state["last_query"] = query.strip()
        except Exception as exc:  # noqa: BLE001
            st.error(f"Search failed: {exc}")
            st.session_state["results"] = []

raw_results = st.session_state.get("results", [])
results = [r for r in raw_results if r.get("seconds", 0) <= max_len * 60]

if raw_results and not results:
    st.info(f"All matches were longer than {max_len} min. Raise the limit in the sidebar.")

if results:
    st.subheader(f"Results for “{st.session_state.get('last_query', '')}”")
    st.caption(f"Showing individual tracks up to {max_len} min.")
    st.dataframe(
        [{k: r[k] for k in ("title", "uploader", "duration")} for r in results],
        width="stretch",
        hide_index=True,
        alt="Search results with title, uploader and duration",
    )

    labels = [f"{i + 1}. {r['title']}" for i, r in enumerate(results)]
    default = st.session_state.get("selected", [])
    selected = st.multiselect("Pick tracks to download", labels, default=default, key="selected")

    with st.container(horizontal=True, vertical_alignment="bottom"):
        dl = st.button("Download selected", icon=":material/download:", type="primary", width="stretch")
        allbtn = st.button("Download all", icon=":material/download_done:", width="stretch")

    if dl or allbtn:
        target_dir = Path(out_dir) if out_dir else None
        try:
            if target_dir is not None:
                target_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            target_dir = None
        if target_dir is None or not target_dir.exists():
            st.error("Download folder does not exist. Fix it in the sidebar.")
        else:
            targets = labels if allbtn else selected
            if not targets:
                st.info("Select at least one track.")
            else:
                bar = st.progress(0.0, text="Starting…")
                done, failed = 0, []
                for i, label in enumerate(targets, 1):
                    idx = int(label.split(".", 1)[0]) - 1
                    r = results[idx]
                    bar.progress(i / len(targets), text=f"Downloading {r['title']}…")
                    try:
                        path = download_one(r["url"], out_dir, quality)
                        if path and path.exists():
                            done += 1
                        else:
                            failed.append(r["title"])
                    except Exception as exc:  # noqa: BLE001
                        failed.append(f"{r['title']} ({exc})")
                bar.empty()
                st.success(f"Downloaded {done}/{len(targets)} to {out_dir}")
                if failed:
                    with st.expander(f"{len(failed)} failed"):
                        for f in failed:
                            st.write(f"- {f}")
else:
    st.info("Search for something to get started.")
