# Poze cu ecranul lui Lerna: uv run --with pyserial --with pillow python poza.py out_dir [json-uri de test...]
# Fara json: o poza cu ce e acum. Cu json-uri: fiecare e trimis ca mesaj de la server (J...), apoi poza.
import glob, json, sys, time, serial
from PIL import Image
out = sys.argv[1]
s = serial.Serial(glob.glob("/dev/cu.usbserial-*")[0], 115200, timeout=0.5)
time.sleep(0.5); s.reset_input_buffer()
def poza(nume, astept=1.2):
    time.sleep(astept); s.reset_input_buffer(); s.write(b"D\n")
    buf = b""; t0 = time.time()
    while b"IMG\n" not in buf and time.time() - t0 < 5: buf += s.read(256)
    buf = buf.split(b"IMG\n", 1)[1]
    while len(buf) < 160 * 128 * 2 and time.time() - t0 < 15: buf += s.read(4096)
    img = Image.new("RGB", (160, 128))
    px = [int.from_bytes(buf[i:i+2], "little") for i in range(0, 160*128*2, 2)]
    img.putdata([(((p >> 11) & 31) * 255 // 31, ((p >> 5) & 63) * 255 // 63, (p & 31) * 255 // 31) for p in px])
    img = img.resize((480, 384), Image.NEAREST); img.save(f"{out}/{nume}.png"); print("salvat", nume)
args = sys.argv[2:]
if not args: poza("acum", 0)
for i in range(0, len(args), 2):
    nume, msg = args[i], args[i + 1]
    for m in msg.split("|||"):
        if m.startswith("K"): s.write((m + "\n").encode()); time.sleep(0.6)   # buton: K0 sus K1 jos K2 stanga K3 dreapta K4 A K5 B
        else: s.write(("J" + m + "\n").encode()); time.sleep(0.15)
    poza(nume)
