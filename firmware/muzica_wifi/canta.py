"""Canta un fisier audio pe boxele Lerna prin USB: ffmpeg -> 8 biti 22050 Hz mono -> Serial 921600.
uv run --with pyserial python canta.py melodie.m4a [volum]"""
import glob, subprocess, sys, time
import serial

RATE, LEAD = 22050, 0.4
VOL = float(sys.argv[2]) if len(sys.argv) > 2 else 0.35
port = glob.glob("/dev/cu.usbserial-*")[0]
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-ac", "1", "-ar", str(RATE),
                      "-af", f"volume={VOL}", "-f", "u8", "-"], capture_output=True, check=True).stdout
s = serial.Serial(port, 921600, timeout=0.5)
# daca placa a repornit la deschiderea portului, astept sa termine cu Wi-Fi-ul
t = time.time(); vazut = False
while time.time() - t < 30:
    l = s.readline()
    if l: vazut = True
    if b"Wi-Fi ok" in l: break
    if not vazut and time.time() - t > 3: break
s.reset_input_buffer()
print(f"{port}: {len(pcm) / RATE:.0f} s, volum {VOL}. Ctrl+C = stop", flush=True)
t0, sent = time.time(), 0
try:
    while sent < len(pcm):
        if sent - (time.time() - t0) * RATE > LEAD * RATE:
            time.sleep(0.01); continue
        s.write(pcm[sent:sent + 1024]); sent += 1024
except KeyboardInterrupt:
    pass
time.sleep(LEAD + 0.5); s.close()
print("gata", flush=True)
