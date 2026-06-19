"""
启动器 — 双击运行，自动打开浏览器
"""
import threading
import time
import webbrowser
from app import app

def open_browser():
    time.sleep(1.5)
    webbrowser.open("http://127.0.0.1:5000")

if __name__ == "__main__":
    print("=" * 45)
    print("  电子器件库存管理系统")
    print("=" * 45)
    print()
    print("  正在启动服务器...")
    print("  浏览器将自动打开")
    print()
    print("  关闭此窗口即停止程序")
    print()
    threading.Thread(target=open_browser, daemon=True).start()
    app.run(host="127.0.0.1", port=5000, debug=False)
