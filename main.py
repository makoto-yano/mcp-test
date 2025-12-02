#!/usr/bin/env python3
"""
シンプルなフォワードプロキシサーバ

使い方:
  python main.py --host 0.0.0.0 --port 8888

クライアント（ブラウザや curl）のプロキシ設定で本サーバを指定してください。
"""

import argparse
import http.client
import socket
import select
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


def now():
	return time.strftime("%Y-%m-%d %H:%M:%S")


class ProxyHTTPRequestHandler(BaseHTTPRequestHandler):
	protocol_version = 'HTTP/1.1'

	def log_message(self, format, *args):
		# Override to print with timestamp
		sys.stdout.write(f"[{now()}] {self.client_address[0]}:{self.client_address[1]} - {format % args}\n")

	def do_CONNECT(self):
		host, sep, port = self.path.partition(":")
		port = int(port) if port else 443
		try:
			remote = socket.create_connection((host, port), timeout=10)
		except Exception as e:
			self.send_error(502, f"Bad gateway: {e}")
			return

		self.send_response(200, 'Connection Established')
		self.end_headers()

		# Tunnel data between client and remote
		client_sock = self.connection
		remote_sock = remote
		client_sock.setblocking(False)
		remote_sock.setblocking(False)

		sockets = [client_sock, remote_sock]
		try:
			while True:
				r, w, x = select.select(sockets, [], sockets, 10)
				if x:
					break
				if not r:
					# timeout
					continue
				for s in r:
					other = remote_sock if s is client_sock else client_sock
					try:
						data = s.recv(8192)
						if not data:
							raise ConnectionResetError()
						other.sendall(data)
					except Exception:
						raise
		except Exception:
			pass
		finally:
			try:
				remote_sock.close()
			except Exception:
				pass

	def _proxy_request(self):
		# Determine target URL/host
		url = self.path
		parsed = urlsplit(url)

		if not parsed.scheme:
			# Absolute-form not provided; use Host header and path
			host_header = self.headers.get('Host')
			if not host_header:
				self.send_error(400, "Bad request: no Host header")
				return
			scheme = 'http'
			netloc = host_header
			path = url
			hostname = host_header.split(':')[0]
			port = int(host_header.split(':')[1]) if ':' in host_header else 80
		else:
			scheme = parsed.scheme
			hostname = parsed.hostname
			port = parsed.port or (443 if scheme == 'https' else 80)
			path = parsed.path or '/'
			if parsed.query:
				path += '?' + parsed.query

		use_https = scheme == 'https'

		# Prepare headers
		out_headers = {}
		for k, v in self.headers.items():
			if k.lower() in ('proxy-connection', 'connection'):
				continue
			out_headers[k] = v

		# Read request body if present
		length = int(self.headers.get('Content-Length', 0) or 0)
		body = self.rfile.read(length) if length else None

		# Forward request to destination
		try:
			if use_https:
				conn = http.client.HTTPSConnection(hostname, port, timeout=10)
			else:
				conn = http.client.HTTPConnection(hostname, port, timeout=10)

			conn.request(self.command, path, body=body, headers=out_headers)
			resp = conn.getresponse()
		except Exception as e:
			self.send_error(502, f"Bad gateway: {e}")
			return

		# Send response status and headers back to client
		self.send_response(resp.status, resp.reason)
		hop_by_hop = ('connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
					  'te', 'trailers', 'transfer-encoding', 'upgrade')
		for key, val in resp.getheaders():
			if key.lower() in hop_by_hop:
				continue
			self.send_header(key, val)
		self.end_headers()

		# Stream response body
		try:
			while True:
				chunk = resp.read(8192)
				if not chunk:
					break
				self.wfile.write(chunk)
		except Exception:
			pass
		finally:
			conn.close()

	def do_GET(self):
		self.log_message('%s %s', self.command, self.path)
		self._proxy_request()

	def do_POST(self):
		self.log_message('%s %s', self.command, self.path)
		self._proxy_request()

	def do_PUT(self):
		self.log_message('%s %s', self.command, self.path)
		self._proxy_request()

	def do_DELETE(self):
		self.log_message('%s %s', self.command, self.path)
		self._proxy_request()


def run_server(host: str, port: int):
	server_address = (host, port)
	ThreadingHTTPServer.allow_reuse_address = True
	httpd = ThreadingHTTPServer(server_address, ProxyHTTPRequestHandler)
	print(f"[{now()}] Proxy server listening on {host}:{port}")
	try:
		httpd.serve_forever()
	except KeyboardInterrupt:
		print('\nShutting down')
		httpd.server_close()


def main():
	parser = argparse.ArgumentParser(description='Simple HTTP/HTTPS forward proxy')
	parser.add_argument('--host', default='0.0.0.0', help='Host to bind (default: 0.0.0.0)')
	parser.add_argument('--port', type=int, default=8888, help='Port to bind (default: 8888)')
	args = parser.parse_args()
	run_server(args.host, args.port)


if __name__ == '__main__':
	main()

