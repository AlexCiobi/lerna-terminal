"""Canta un fisier audio pe boxele Lerna: ffmpeg -> 8 biti 22050 Hz mono -> Serial."""
import glob, subprocess, sys, time
import serial

RATE, LEAD, VOL = 22050, 0.4, float(sys.argv[2]) if len(sys.argv) > 2 else 0.5
port = glob.glob("/dev/cu.usbserial-*")[0]
pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", sys.argv[1], "-ac", "1", "-ar", str(RATE),
                      "-af", f"volume={VOL}", "-f", "u8", "-"], capture_output=True, check=True).stdout
pcm += bytes([128]) * RATE
s = serial.Serial(port, 921600)
time.sleep(2.5)  # ESP-ul reporneste la deschiderea portului
print(f"{port}: {len(pcm) / RATE:.0f} s, volum {VOL}. Ctrl+C = stop")
t0, sent = time.time(), 0
try:
    while sent < len(pcm):
        ahead = sent - (time.time() - t0) * RATE
        if ahead > LEAD * RATE:
            time.sleep(0.01)
            continue
        s.write(pcm[sent:sent + 1024]); sent += 1024
except KeyboardInterrupt:
    pass
s.write(bytes([128]) * 8192); s.flush(); s.close()
