import base64
import getpass
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
import subprocess

REPO = "aslantahir317-dot/Merhaba"
AGENTS = ("chatgpt", "grok", "deepseek")
QUEUES = {name: "bridge/agents/" + name + "/request.json" for name in AGENTS}
RESULTS = {name: "bridge/agents/" + name + "/result.json" for name in AGENTS}
API = "https://api.github.com"
PROJECT = Path.home() / "KOD-AI-LOCAL"

ALLOWED = {
    "pwd": ["pwd"],
    "list": ["ls", "-la"],
    "python_version": ["python", "--version"],
    "git_status": ["git", "-C", str(PROJECT), "status", "--short"],
    "project_list": ["ls", "-la", str(PROJECT)],
    "disk_space": ["df", "-h", str(Path.home())],
    "project_size": ["du", "-sh", str(PROJECT)],
    "git_log": ["git", "-C", str(PROJECT), "log", "-5", "--oneline"],
    "show_backend": ["sed", "-n", "1,260p", str(PROJECT / "kod" / "backend" / "main.py")],
    "show_backend_tail": ["sed", "-n", "261,520p", str(PROJECT / "kod" / "backend" / "main.py")],
    "show_api": ["sed", "-n", "1,260p", str(PROJECT / "kod" / "backend" / "kod_api.py")],
    "show_requirements": ["sed", "-n", "1,160p", str(PROJECT / "kod" / "backend" / "requirements.txt")],
}

def api(token, method, path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request(
        API + path, data=data, method=method,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": "Bearer " + token,
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "KOD-Termux-Bridge"
        }
    )
    with urllib.request.urlopen(req, timeout=20) as response:
        raw = response.read()
        return json.loads(raw) if raw else {}

def read_file(token, path):
    item = api(token, "GET", f"/repos/{REPO}/contents/{path}")
    content = base64.b64decode(item["content"]).decode("utf-8")
    return json.loads(content), item["sha"]

def write_file(token, path, content, sha, message):
    encoded = base64.b64encode(json.dumps(content, ensure_ascii=False, indent=2).encode()).decode()
    payload = {"message": message, "content": encoded, "sha": sha}
    api(token, "PUT", f"/repos/{REPO}/contents/{path}", payload)

def main():
    if not PROJECT.is_dir():
        raise SystemExit("KOD-AI-LOCAL klasörü bulunamadı.")
    print("KOD Termux Bridge | Güvenli izinli komut modu")
    token = getpass.getpass("GitHub fine-grained token (ekranda görünmez): ").strip()
    if not token:
        raise SystemExit("Token girilmedi.")
    print("Bağlantı deneniyor...")
    for name in AGENTS:
        read_file(token, QUEUES[name])
        read_file(token, RESULTS[name])
    print("Bağlandı. ChatGPT / Grok / DeepSeek kuyrukları 15 saniyede bir kontrol edilecek. Çıkış: Ctrl+C")
    last_ids = {name: None for name in AGENTS}
    while True:
        try:
            for name in AGENTS:
                request, queue_sha = read_file(token, QUEUES[name])
                request_id = request.get("id")
                if request.get("status") != "pending" or not request_id or request_id == last_ids[name]:
                    continue
                command = request.get("command", "")
                print("\nYeni istek [" + name + "]:", request_id)
                print("Komut türü:", command)
                argv = ALLOWED.get(command)
                if argv is None:
                    output, ok = "REDDEDİLDİ: İzin verilmeyen komut türü.", False
                else:
                    print("Sabit izin listesindeki komut çalıştırılıyor.")
                    result = subprocess.run(argv, cwd=str(PROJECT), text=True, capture_output=True, timeout=20)
                    output = (result.stdout + result.stderr).strip()[:4000]
                    ok = result.returncode == 0
                result_data = {"id": request_id, "provider": name, "status": "done", "ok": ok, "output": output}
                try:
                    _, result_sha = read_file(token, RESULTS[name])
                    write_file(token, RESULTS[name], result_data, result_sha, "Termux bridge result: " + name)
                    request["status"] = "received"
                    write_file(token, QUEUES[name], request, queue_sha, "Acknowledge bridge request: " + name)
                    print("[" + name + "] Sonuç GitHub’a gönderildi.")
                except Exception as err:
                    print("[" + name + "] Sonuç gönderilemedi:", err)
                last_ids[name] = request_id
            time.sleep(15)
        except KeyboardInterrupt:
            print("\nKöprü kapatıldı.")
            break
        except Exception as err:
            print("Bağlantı hatası:", err)
            time.sleep(15)

if __name__ == "__main__":
    main()
