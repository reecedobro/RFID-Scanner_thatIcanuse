from machine import Pin,PWM
from mfrc522 import MFRC522
import time
from utime import sleep
from machine import Pin, I2C
from ssd1306 import SSD1306_I2C
import utime
import urandom
import _thread

# Set up scanner and SPI and the pins we're using for it
past_uid = None
reader = MFRC522(spi_id=0, sck=2, mosi=3, miso=4, cs=1, rst=0)
reader.init()

# Set up the pin for buzzer
buzz = Pin(21, Pin.OUT)

# Set up I2C and the pins we're using for it
i2c=I2C(1,sda=Pin(26), scl=Pin(27), freq=400000)
display = SSD1306_I2C(128, 64, i2c)
sda_pin = Pin(26, Pin.IN, Pin.PULL_UP)
scl_pin = Pin(27, Pin.IN, Pin.PULL_UP)

# ---------------- Buzzer Functions ----------------
buzzer_lock = _thread.allocate_lock()

def _async_beep(duration_ms, times):
    for i in range(times):
        with buzzer_lock:
            buzz.value(1)
        utime.sleep_ms(duration_ms)
        with buzzer_lock:
            buzz.value(0)
        
        # Pause between beeps if repeating more than once
        if i < times - 1:
            utime.sleep_ms(50)

def beep(duration_ms=50, times=1):
    try:
        _thread.start_new_thread(_async_beep, (duration_ms, times))
    except Exception:
        # Fallback if thread creation fails
        for i in range(times):
            buzz.value(1)
            utime.sleep_ms(duration_ms)
            buzz.value(0)
            if i < times - 1:
                utime.sleep_ms(50)
                
# ----------------read card --------
def read_card():
    global past_uid
    (stat, _) = reader.request(reader.REQIDL)
    if stat != reader.OK:
      utime.sleep_ms(100)
      return

    (stat, uid) = reader.SelectTagSN()
    if stat != reader.OK:
      return

    uid_val = int.from_bytes(bytes(uid), "little", False)

    # Only process if this is a new card
    if uid_val != past_uid:
      past_uid = uid_val  # store this UID as the "past" one

      # Beep once
      beep()

      # Read UUID from sector 1 block 0
      (stat, data) = reader.readSectorBlock(uid, sector=1, block=0, keyB=[255, 255, 255, 255, 255, 255])
      if stat == reader.OK:
        uuid_bytes = bytes(data)
        print(format_uuid(uuid_bytes))
      else:
        print("UUID read failed")
        beep(1000)

    sleep(0.2)
        
# ----------------write card------------------
def write_card():
    global past_uid
    reader.init()
    (stat, _) = reader.request(reader.REQIDL)
    if stat != reader.OK:
        utime.sleep_ms(100)
        return

    (stat, uid) = reader.SelectTagSN()
    if stat != reader.OK:
        return

    uid_val = bytes(uid)

    # Only act if this is a new card
    if uid_val != past_uid:
        past_uid = uid_val

        beep()  # beep on new card

        # Generate UUID v4
        uuid_bytes = uuid4_bytes()
        print(format_uuid(uuid_bytes))

        # Write UUID to sector 1, block 0
        if reader.writeSectorBlock(uid, sector=1, block=0, data=list(uuid_bytes), keyB=[255, 255, 255, 255, 255, 255]) == reader.OK:
            (stat, data) = reader.readSectorBlock(uid, 1, 0, keyB=[255, 255, 255, 255, 255, 255])
        else:
            print("Write failed")
            beep(500,3)
            

    utime.sleep_ms(200)


# ---------------- UUID related functions ----------------
def uuid4_bytes(): #generates a random Version 4 UUID in raw byte form
    b = bytearray(16)
    for i in range(16):
        b[i] = urandom.getrandbits(8)

    b[6] = (b[6] & 0x0F) | 0x40  # version 4
    b[8] = (b[8] & 0x3F) | 0x80  # variant
    return b

def format_uuid(b): #allows for uuid to be printed to make it less hard for me to read
    return (
        f"{b[0]:02x}{b[1]:02x}{b[2]:02x}{b[3]:02x}-"
        f"{b[4]:02x}{b[5]:02x}-"
        f"{b[6]:02x}{b[7]:02x}-"
        f"{b[8]:02x}{b[9]:02x}-"
        f"{b[10]:02x}{b[11]:02x}{b[12]:02x}{b[13]:02x}{b[14]:02x}{b[15]:02x}"
    )






# Main Loop
print("Ready — scan cards")


while True:
    read_card()
    
    
    

