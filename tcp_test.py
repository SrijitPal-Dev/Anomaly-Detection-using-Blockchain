import socket

BROKER = "172.20.78.117"
PORT = 1883

print(f"Trying TCP connect to {BROKER}:{PORT} ...")
try:
    with socket.create_connection((BROKER, PORT), timeout=5) as s:
        print("TCP connection OK ✅")
except Exception as e:
    print("TCP connection FAILED ❌:", repr(e))
