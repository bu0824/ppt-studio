# -*- coding: utf-8 -*-
"""PPT 工坊 · EXE 启动器
起本地 HTTP 服务（127.0.0.1），提供界面与生成 API，自动打开浏览器。
离线可用；联网功能（WorkBuddy 桥接 / API）在界面里使用。
"""
import http.server
import json
import os
import socket
import sys
import threading
import webbrowser
from urllib.parse import urlparse, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine

def app_dir():
    """PyInstaller 打包后从 _MEIPASS 读资源；源码运行从项目目录读"""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = app_dir()
INDEX = os.path.join(ROOT, "dist", "PPT工坊_网页便携版.html")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


PORT = free_port()

# 输出目录：打包后写到 exe 同级的 导出文件/ 目录；源码运行写到 dist/
if getattr(sys, "frozen", False):
    OUT_DIR = os.path.join(os.path.dirname(sys.executable), "导出文件")
else:
    OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "dist")
os.makedirs(OUT_DIR, exist_ok=True)


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, data, ctype="application/json; charset=utf-8"):
        if isinstance(data, (dict, list)):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        elif isinstance(data, str):
            data = data.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            try:
                with open(INDEX, "r", encoding="utf-8") as f:
                    html = f.read()
                # 注入本地能力标记 + 覆盖导出函数，增加 PPTX 导出
                patch = """
<script>
window.PPT_LOCAL = true;
(function(){
  const old = document.getElementById('btnHtml').onclick;
  document.getElementById('btnHtml').onclick = function(){ old && old(); };
  if(!document.getElementById('btnPptx')){
    const b=document.createElement('button');b.className='btn primary sm';b.id='btnPptx';b.textContent='导出 PPTX';
    document.querySelector('.topbar .spacer').after(b);
    b.onclick=async()=>{
      try{const r=await fetch('/api/pptx',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(deck)});
        const j=await r.json();if(j.ok){window.open('/api/download/'+encodeURIComponent(j.file),'_blank');toast('PPTX 已生成');}else toast('失败：'+j.error);
      }catch(e){toast('失败：'+e.message);}
    };
    document.getElementById('btnJson').insertAdjacentHTML('afterend','');
  }
})();
</script>
"""
                html = html.replace("</body>", patch + "</body>")
                self._send(200, html, "text/html; charset=utf-8")
            except Exception as e:
                self._send(500, {"error": str(e)})
        elif path.startswith("/api/download/"):
            name = os.path.basename(unquote(path.split("/api/download/")[-1]))
            fp = os.path.join(OUT_DIR, name)
            if os.path.exists(fp):
                with open(fp, "rb") as f:
                    self._send(200, f.read(), "application/vnd.openxmlformats-officedocument.presentationml.presentation")
            else:
                self._send(404, {"error": "not found"})
        elif path == "/api/health":
            self._send(200, {"ok": True, "app": "PPT工坊", "version": "1.0"})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        n = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(n)
        try:
            data = json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:
            data = {}
        if path == "/api/html":
            try:
                h = engine.build_html(data)
                self._send(200, {"ok": True, "html": h})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
        elif path == "/api/pptx":
            try:
                title = (data.get("title") or "演示").replace("/", "_").replace("\\", "_")
                fp = os.path.join(OUT_DIR, f"{title}.pptx")
                engine.build_pptx(data, fp)
                self._send(200, {"ok": True, "file": os.path.basename(fp)})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
        elif path == "/api/parse":
            try:
                txt = data.get("text", "")
                self._send(200, {"ok": True, "deck": engine.parse_outline(txt)})
            except Exception as e:
                self._send(500, {"ok": False, "error": str(e)})
        else:
            self._send(404, {"error": "not found"})


def main():
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    url = f"http://127.0.0.1:{PORT}/"
    print("=" * 52)
    print("  PPT 工坊 已启动")
    print(f"  地址: {url}")
    print("  关闭: 直接关闭此窗口")
    print("=" * 52)
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
