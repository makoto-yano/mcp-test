# mcp-test

Author: Makoto Yano (<https://github.com/makoto-yano>)

Simple HTTP/HTTPS forward proxy implemented in Python (standard library only).

## Features

- Forwards HTTP requests (GET/POST/PUT/DELETE)
- Supports `CONNECT` for HTTPS tunneling
- Minimal logging to stdout
- CLI options: `--host`, `--port`

## Usage

Run the proxy:

```bash
python3 main.py --host 0.0.0.0 --port 8888
```

Example with curl (HTTP):

```bash
curl -x http://localhost:8888 http://example.com
```

Example with curl (HTTPS):

```bash
curl -x http://localhost:8888 https://example.com
```

## Notes

- This is a simple educational proxy. Do not use it in production without adding authentication, access control, and logging to files.
- No caching, no TLS interception.

## License

MIT
