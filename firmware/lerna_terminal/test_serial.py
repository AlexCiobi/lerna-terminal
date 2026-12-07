# Trimite comenzi pe Serial si arata ce raspunde Lerna: uv run --with pyserial python test_serial.py "T" "P" "S"
import glob, sys, time, serial
port = (glob.glob("/dev/cu.usbserial-*") or [""])[0]
s = serial.Serial(port, 115200, timeout=0.2)
time.sleep(2.5); s.reset_input_buffer()
for cmd in sys.argv[1:]:
    if cmd == "T": cmd = f"T{int(time.time())}"
    s.write((cmd + "\n").encode())
    fin = time.time() + (90 if cmd in "PS" else 3)
    tacere = time.time()
    while time.time() < fin and time.time() - tacere < 25:
        l = s.readline().decode(errors="ignore").strip()
        if l and not l.startswith("mic "): print(l); tacere = time.time()
        if cmd == "P" and l.count("perft") and "43238" in l: break
        if cmd == "S" and "complicata" in l: break
