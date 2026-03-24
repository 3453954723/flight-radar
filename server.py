#!/usr/bin/env python3
"""
航班监控服务器 - 带CORS代理
运行: python3 server.py [端口]
默认端口: 8080
"""

import http.server
import socketserver
import urllib.request
import json
import sys
from urllib.parse import urlparse, parse_qs
import os

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
DIRECTORY = os.path.dirname(os.path.abspath(__file__))

# CORS 代理目标
PROXY_TARGETS = {
    '/api/fr24': 'https://data-cloud.flightradar24.com/zones/fcgi/js/zones.js',
    '/api/opensky': 'https://opensky-network.org/api/states/all',
}


class CORSProxyHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIRECTORY, **kwargs)

    def do_OPTIONS(self):
        """处理预检请求"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # 检查是否为代理请求
        if path in PROXY_TARGETS:
            self.proxy_request(PROXY_TARGETS[path])
        elif path.startswith('/api/flight/'):
            # 单个航班追踪
            flight_id = path.split('/')[-1]
            self.proxy_flight(flight_id)
        else:
            # 静态文件
            super().do_GET()

    def proxy_request(self, target_url):
        """代理请求到目标URL"""
        try:
            req = urllib.request.Request(target_url)
            req.add_header('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36')
            
            with urllib.request.urlopen(req, timeout=15) as response:
                data = response.read()
                
                self.send_response(200)
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Content-Type', 'application/javascript')
                self.send_header('Content-Length', len(data))
                self.end_headers()
                self.wfile.write(data)
                
            print(f"[PROXY] {target_url} -> 200 OK")
            
        except urllib.error.URLError as e:
            print(f"[PROXY] Error: {e}")
            self.send_response(502)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-Type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({'error': str(e)}).encode())

    def proxy_flight(self, flight_id):
        """代理单个航班请求"""
        try:
            # FR24 航班详情 API
            url = f'https://data-live.flightradar24.com/clickhandler/?flight={flight_id}'
            req = urllib.request.Request(url)
            req.add_header('User-Agent', 'Mozilla/5.0')
            
            with urllib.request.urlopen(req, timeout=15) as response:
                data = response.read()
                
                self.send_response(200)
                self.send_header('Access-Control-Allow-Origin', '*')
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(data)
                
        except Exception as e:
            self.send_response(502)
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({'error': str(e)}).encode())

    def end_headers(self):
        """为所有响应添加CORS头"""
        self.send_header('Access-Control-Allow-Origin', '*')
        super().end_headers()

    def log_message(self, format, *args):
        """自定义日志格式"""
        print(f"[{self.log_date_time_string()}] {args[0]}")


def main():
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("", PORT), CORSProxyHandler) as httpd:
        print(f"""
╔══════════════════════════════════════════════════════════╗
║           ✈️ 航班监控服务器已启动                        ║
╠══════════════════════════════════════════════════════════╣
║  本地访问: http://localhost:{PORT:<4}                       ║
║  局域网:   http://<本机IP>:{PORT:<4}                        ║
╠══════════════════════════════════════════════════════════╣
║  API 端点:                                               ║
║  • /api/fr24     - FR24 全球航班数据                     ║
║  • /api/opensky  - OpenSky 航班数据                      ║
║  • /api/flight/<id> - 单个航班详情                       ║
╠══════════════════════════════════════════════════════════╣
║  按 Ctrl+C 停止服务器                                    ║
╚══════════════════════════════════════════════════════════╝
""")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[服务器已停止]")


if __name__ == '__main__':
    main()
