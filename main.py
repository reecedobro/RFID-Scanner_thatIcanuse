from machine import Pin, I2C
from mfrc522 import MFRC522
import utime
import urandom
import _thread
import sys
import select

KEY_B = [255, 255, 255, 255, 255, 255]

# ---------------- Hardware setup ----------------
reader = MFRC522(spi_id=0, sck=2, mosi=3, miso=4, cs=1, rst=0)
reader.init()

buzz = Pin(21, Pin.OUT)
switch = Pin(20, Pin.IN, Pin.PULL_UP)

# I2C display (don't re-configure pins 26/27 as plain inputs afterwards,
# that breaks the I2C bus)


# ---------------- State ----------------
last_raw_state = switch.value()
last_change_ms = utime.ticks_ms()
DEBOUNCE_MS = 50
duplicate_count=0
CYCLE_MS = 100
DUPLICATE_RESET_PASSES = 3
past_uid = None
screen_dirty = True
mode = "read"

# Poll object for non-blocking stdin (kept for optional PC input later)
poll = select.poll()
poll.register(sys.stdin, select.POLLIN)

now = utime.ticks_ms()
next_cycle_ms = utime.ticks_add(now, CYCLE_MS)


# ---------------- Buzzer ----------------
def _async_beep(duration_ms, times):
    for i in range(times):
        buzz.value(1)
        utime.sleep_ms(duration_ms)
        buzz.value(0)
        if i < times - 1:
            utime.sleep_ms(50)


def beep(duration_ms=50, times=1):
    try:
        _thread.start_new_thread(_async_beep, (duration_ms, times))
    except Exception:
        # Thread already running / couldn't start: do it inline
        _async_beep(duration_ms, times)


# ---------------- UUID helpers ----------------
def uuid4_bytes():
    b = bytearray(16)
    for i in range(16):
        b[i] = urandom.getrandbits(8)
    b[6] = (b[6] & 0x0F) | 0x40  # version 4
    b[8] = (b[8] & 0x3F) | 0x80  # variant
    return b


def format_uuid(b):
    return (
        f"{b[0]:02x}{b[1]:02x}{b[2]:02x}{b[3]:02x}-"
        f"{b[4]:02x}{b[5]:02x}-"
        f"{b[6]:02x}{b[7]:02x}-"
        f"{b[8]:02x}{b[9]:02x}-"
        f"{b[10]:02x}{b[11]:02x}{b[12]:02x}{b[13]:02x}{b[14]:02x}{b[15]:02x}"
    )


def update_switch_mode():
    global last_raw_state, last_change_ms
    raw = switch.value()
    now = utime.ticks_ms()
    if raw != last_raw_state:
        last_raw_state = raw
        last_change_ms = now
    elif utime.ticks_diff(now, last_change_ms) >= DEBOUNCE_MS:
        desired_mode = "write" if raw == 0 else "read"
        set_mode(desired_mode)


def check_pc_input():
    """Non-blocking read of one line from USB serial, or None."""
    if poll.poll(0):
        return sys.stdin.readline().strip()
    return None


def handle_command(cmd):
    set_mode(cmd.lower())


def find_uid():
    (stat, _) = reader.request(reader.REQALL)
    if stat != reader.OK:
        if stat == reader.ERR:
            reader.init()
        return None
    (stat, uid) = reader.SelectTagSN()
    if stat != reader.OK:
        return None
    return bytes(uid)

def update_screen(now):
    global screen_dirty
    if not screen_dirty:
        return
    # draw_screen(now)
    screen_dirty = False


def read_card(now):
    global past_uid, duplicate_count, screen_dirty
    uid = find_uid()
    print(uid)
    if uid is None:
        return

    if uid == past_uid:
        print("Card already scanned")
        duplicate_count += 1
        if duplicate_count >= DUPLICATE_RESET_PASSES:
            past_uid = None
            duplicate_count = 0
        return
        

    beep()
    (stat, data) = reader.readSectorBlock(list(uid), sector=1, block=0, keyB=KEY_B)
    if stat == reader.OK:
        past_uid = uid
        print(format_uuid(bytes(data)))
        screen_dirty = True
    else:
        print("UUID read failed")
        beep(1000)
        screen_dirty = True


def write_card(now):
    global past_uid, screen_dirty
    uid = find_uid()
    if uid is None:
        return

    if uid == past_uid:
        print("Card already scanned")
        return

    beep()
    uuid_bytes = uuid4_bytes()
    if reader.writeSectorBlock(list(uid), sector=1, block=0,
                               data=list(uuid_bytes), keyB=KEY_B) == reader.OK:
        past_uid = uid
        print(format_uuid(uuid_bytes))
        beep()
        screen_dirty = True
    else:
        print("Write failed")
        beep(500, 3)
        screen_dirty = True


while True:
    now = utime.ticks_ms()

    if utime.ticks_diff(now, next_cycle_ms) < 0:
        continue

    update_screen(now)

    if mode == "read":
        read_card(now)
    elif mode == "write":
        write_card(now)