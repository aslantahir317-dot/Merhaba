import base64
import getpass
import json
import time
import urllib.error
import urllib.request
from pathlib import Path
import subprocess

REPO = "aslantahir317-dot/Merhaba"
QUEUE = "bridge/request.json"
RESULT = "bridge/result.json"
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
    read_file(token, QUEUE)
    print("Bağlandı. Yeni istekler 15 saniyede bir kontrol edilecek. Çıkış: Ctrl+C")
    last_id = None
    while True:
        try:
            request, queue_sha = read_file(token, QUEUE)
            request_id = request.get("id")
            if request.get("status") == "pending" and request_id and request_id != last_id:
                command = request.get("command", "")
                print("\nYeni istek:", request_id)
                print("Komut türü:", command)
                argv = ALLOWED.get(command)
                if argv is None:
                    output = "REDDEDİLDİ: İzin verilmeyen komut türü."
                    ok = False
                else:
                    answer = input("Bu izinli komutu çalıştırayım mı? (evet/hayır): ").strip().lower()
                    if answer not in ("e", "evet", "y", "yes"):
                        output, ok = "Kullanıcı tarafından reddedildi.", False
                    else:
                        cwd = str(PROJECT) if command != "pwd" else str(PROJECT)
                        result = subprocess.run(argv, cwd=cwd, text=True, capture_output=True, timeout=20)
                        output = (result.stdout + result.stderr).strip()[:4000]
                        ok = result.returncode == 0
                result_data = {"id": request_id, "status": "done", "ok": ok, "output": output}
                try:
                    old_result, result_sha = read_file(token, RESULT)
                    write_file(token, RESULT, result_data, result_sha, "Termux bridge result")
                    request["status"] = "received"
                    write_file(token, QUEUE, request, queue_sha, "Acknowledge Termux bridge request")
                    print("Sonuç GitHub'a gönderildi.")
                except Exception as err:
                    print("Sonuç gönderilemedi:", err)
                last_id = request_id
            time.sleep(15)
        except KeyboardInterrupt:
            print("\nKöprü kapatıldı.")
            break
        except Exception as err:
            print("Bağlantı hatası:", err)
            time.sleep(15)

if __name__ == "__main__":
    main()
