"""Trimite un fisier audio la Lerna prin Wi-Fi: ffmpeg -> 8 biti 22050 Hz mono -> TCP 7000."""
import socket, subprocess, sys, time

host = sys.argv[3] if len(sys.argv) > 3 else "lerna.local"
VOL = float(sys.argv[2]) if len(sys.argv) > 2 else 0.35
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-ac", "1", "-ar", "22050",
                      "-af", f"volume={VOL}", "-f", "u8", "-"], capture_output=True, check=True).stdout
for i in range(300):  # astept pana porneste placa (max 5 min)
    try:
        s = socket.create_connection((host, 7000), timeout=3); break
    except OSError:
        time.sleep(1)
else:
    sys.exit("nu gasesc Lerna in retea")
print(f"canta pe {s.getpeername()[0]}, {len(pcm) / 22050:.0f} s, volum {VOL}", flush=True)
s.settimeout(None)
s.sendall(pcm + bytes([128]) * 22050)
time.sleep(2); s.close()
