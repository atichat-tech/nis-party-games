#!/usr/bin/env python3
"""NIS Party ทายเพลง — เซิร์ฟเวอร์สำหรับเปิดเกมบน iPad

รันบน Mac แล้วเปิดลิงก์ที่แสดงบนหน้าจอด้วย Safari บน iPad (ต้องอยู่ Wi-Fi เดียวกัน)

  python3 server.py              # ใช้โฟลเดอร์ Music/ ข้างไฟล์นี้
  python3 server.py --port 8080
  python3 server.py --music /path/to/Music

โครงสร้างเพลง: Music/<ชุดที่ 1>/ และ Music/<ชุดที่ 2>/ (เรียงตามชื่อโฟลเดอร์)
ในแต่ละชุด เพลงเรียงตามเลขหน้าชื่อไฟล์ เช่น "1.ชื่อเพลง-ศิลปิน.mp3"
"""
import argparse
import http.server
import json
import os
import re
import socket
import socketserver
import unicodedata
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
AUDIO_EXT = {".mp3", ".m4a", ".aac", ".wav", ".mp4"}


def natural_key(name):
    m = re.match(r"\s*(\d+)", name)
    return (int(m.group(1)) if m else 10**9, name)


def parse_song(filename):
    stem = os.path.splitext(filename)[0]
    stem = unicodedata.normalize("NFC", stem)
    stem = re.sub(r"^\s*\d+\s*[.\-_)\s]\s*", "", stem)  # ตัดเลขลำดับหน้าชื่อ
    instrumental = "ดนตรีล้วน" in stem
    stem = stem.replace("ดนตรีล้วน", "")
    stem = stem.replace("_", " ")
    stem = re.sub(r"\s+", " ", stem).strip(" -")
    title, artist = stem, ""
    if "-" in stem:
        title, artist = [s.strip() for s in stem.split("-", 1)]
    return {"title": title, "artist": artist, "instrumental": instrumental}


def list_sets(music_dir):
    sets = []
    if not os.path.isdir(music_dir):
        return sets
    folders = sorted(
        (d for d in os.listdir(music_dir)
         if os.path.isdir(os.path.join(music_dir, d)) and not d.startswith(".")),
        key=lambda d: natural_key(re.sub(r"\D+", " ", d).strip() or d),
    )
    for folder in folders:
        files = sorted(
            (f for f in os.listdir(os.path.join(music_dir, folder))
             if not f.startswith(".") and os.path.splitext(f)[1].lower() in AUDIO_EXT),
            key=natural_key,
        )
        songs = []
        for f in files:
            song = parse_song(f)
            song["file"] = f
            song["url"] = "/music/" + urllib.parse.quote(folder) + "/" + urllib.parse.quote(f)
            songs.append(song)
        sets.append({"name": unicodedata.normalize("NFC", folder), "songs": songs})
    return sets


def make_handler(music_dir):
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=os.path.join(ROOT, "app"), **kw)

        def end_headers(self):
            self.send_header("Cache-Control", "no-store" if self.path.startswith("/api") else "public, max-age=600")
            super().end_headers()

        def translate_path(self, path):
            p = urllib.parse.urlparse(path).path
            if p.startswith("/music/"):
                rel = urllib.parse.unquote(p[len("/music/"):])
                full = os.path.normpath(os.path.join(music_dir, rel))
                if full.startswith(os.path.normpath(music_dir) + os.sep):
                    return full
                return os.path.join(music_dir, "__forbidden__")
            return super().translate_path(path)

        def do_GET(self):
            if urllib.parse.urlparse(self.path).path == "/api/songs":
                body = json.dumps({"sets": list_sets(music_dir)}, ensure_ascii=False).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path in ("/", ""):
                self.path = "/index.html"
            super().do_GET()

        def log_message(self, fmt, *args):
            pass  # เงียบ ไม่พิมพ์ทุก request

    return Handler


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--music", default=os.path.join(ROOT, "Music"))
    args = ap.parse_args()
    music_dir = os.path.abspath(args.music)

    sets = list_sets(music_dir)
    print("\n  NIS Party ทายเพลง")
    print("  ─────────────────────────────")
    for s in sets:
        print(f"  {s['name']}: {len(s['songs'])} เพลง")
    if len(sets) < 2:
        print("  ⚠️  ต้องมีโฟลเดอร์เพลง 2 ชุดใน", music_dir)
    print(f"\n  เปิดบน iPad (Wi-Fi เดียวกัน):  http://{lan_ip()}:{args.port}")
    print(f"  เปิดบน Mac เครื่องนี้:          http://localhost:{args.port}")
    print("\n  ปิดเซิร์ฟเวอร์: กด Control + C\n")

    with Server(("0.0.0.0", args.port), make_handler(music_dir)) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n  ปิดเซิร์ฟเวอร์แล้ว")


if __name__ == "__main__":
    main()
