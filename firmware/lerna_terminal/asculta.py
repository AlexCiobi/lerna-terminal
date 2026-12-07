# Asculta Serialul lui Lerna N secunde, cu "T" si "M" trimise la inceput: uv run --with pyserial python asculta.py 150 > log.txt
import glob, sys, time, serial
s = serial.Serial((glob.glob("/dev/cu.usbserial-*") or [""])[0], 115200, timeout=0.2)
time.sleep(2.5)
s.write(f"T{int(time.time())}\nM\n".encode())
fin = time.time() + float(sys.argv[1] if len(sys.argv) > 1 else 120)
while time.time() < fin:
    l = s.readline().decode(errors="ignore").strip()
    if l: print(f"{time.time():.2f} {l}", flush=True)
