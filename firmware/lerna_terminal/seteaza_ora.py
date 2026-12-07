# Potriveste ora pe Lerna prin USB: uv run --with pyserial python seteaza_ora.py [port] [secunde de ascultat]
import glob, sys, time, serial
port = sys.argv[1] if len(sys.argv) > 1 else (glob.glob("/dev/cu.usbserial-*") or [""])[0]
asculta = float(sys.argv[2]) if len(sys.argv) > 2 else 3
s = serial.Serial(port, 115200, timeout=0.2)  # deschiderea porturilor reseteaza ESP-ul
fin = time.time() + 8
while time.time() < fin:
    l = s.readline().decode(errors="ignore").strip()
    if l: print(l)
    if "Lerna pornit" in l: break
s.write(f"T{int(time.time())}\n".encode())
fin = time.time() + asculta
while time.time() < fin:
    l = s.readline().decode(errors="ignore").strip()
    if l: print(l)
