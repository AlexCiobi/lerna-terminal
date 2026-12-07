# Trimite lui Lerna o fraza scrisa si arata ce ecrane desenează: uv run --with pyserial python test_voce.py "pune un timer de 2 minute"
import glob, sys, time, serial
s = serial.Serial(glob.glob("/dev/cu.usbserial-*")[0], 115200, timeout=0.2)
s.dtr = False; s.rts = True; time.sleep(0.1); s.rts = False   # repornire, ca sa stim cand e conectat
t0 = time.time()
while time.time() - t0 < 45:
    l = s.readline().decode(errors="ignore").strip()
    if "server conectat" in l: break
for fraza in sys.argv[1:]:
    s.write(f"V{fraza}\n".encode()); print(">>", fraza)
    t0 = time.time(); tl = time.time()
    while time.time() - t0 < 90 and time.time() - tl < 20:
        l = s.readline().decode(errors="ignore").strip()
        if l.startswith(("ecran", "Wi-Fi", "server")): print(f"{time.time()-t0:5.1f}s {l}"); tl = time.time()
