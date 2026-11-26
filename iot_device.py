"""
Proyek Mini - Dashboard Node-RED untuk Kontrol Relay dan Monitoring Suhu
Simulasi perangkat (Python) yang meniru ESP32:
  - Kirim suhu DHT22 (simulasi) setiap 3 detik
  - Terima perintah relay "ON"/"OFF"  -> GPIO 26
  - Terima nilai PWM 0-255            -> kecerahan LED di GPIO 2

Jalankan: python iot_device.py
Dependensi: pip install paho-mqtt
"""
import time
import random
import threading
import paho.mqtt.client as mqtt

# ================= KONFIGURASI =================
NIM = "2410020053"   # <-- GANTI dengan NIM kamu (harus sama dengan di flow Node-RED)

MQTT_BROKER = "localhost"
MQTT_PORT = 1883
MQTT_CLIENT_ID = f"PythonDevice-{NIM}"

TOPIC_SUHU = f"iot/{NIM}/sensor/suhu"
TOPIC_RELAY = f"iot/{NIM}/aktuator/relay"
TOPIC_PWM = f"iot/{NIM}/aktuator/pwm"
TOPIC_STATUS_RELAY = f"iot/{NIM}/status/relay"
TOPIC_STATUS_PWM = f"iot/{NIM}/status/pwm"

PIN_RELAY = 26      # GPIO 26 -> relay
PIN_LED = 2         # GPIO 2  -> LED (PWM)
INTERVAL_PUBLISH = 3  # detik (sesuai tugas)

# ================= STATE GLOBAL =================
relay_state = "OFF"
pwm_value = 0

# ================= GPIO =================
# Jika dijalankan di Raspberry Pi, pakai RPi.GPIO sungguhan.
# Jika tidak ada (PC/laptop), otomatis mode simulasi (hanya print).
try:
    import RPi.GPIO as GPIO
    GPIO.setmode(GPIO.BCM)
    GPIO.setup(PIN_RELAY, GPIO.OUT)
    GPIO.setup(PIN_LED, GPIO.OUT)
    _pwm = GPIO.PWM(PIN_LED, 1000)
    _pwm.start(0)
    GPIO_REAL = True
except (ImportError, RuntimeError):
    GPIO_REAL = False
    print("[GPIO] RPi.GPIO tidak tersedia -> mode SIMULASI")


def set_relay(on: bool):
    if GPIO_REAL:
        GPIO.output(PIN_RELAY, GPIO.HIGH if on else GPIO.LOW)
    print(f"[GPIO {PIN_RELAY}] RELAY {'ON' if on else 'OFF'}")


def set_led_pwm(value: int):
    duty = value / 255 * 100
    if GPIO_REAL:
        _pwm.ChangeDutyCycle(duty)
    bar = "#" * int(duty / 5)
    print(f"[GPIO {PIN_LED}] PWM={value}/255 ({duty:.0f}%) |{bar:<20}|")


# ================= CALLBACK MQTT =================
def on_connect(client, userdata, flags, rc):
    if rc == 0:
        print("[MQTT] Terhubung ke broker")
        client.subscribe([(TOPIC_RELAY, 0), (TOPIC_PWM, 0)])
        print(f"[MQTT] Subscribe: {TOPIC_RELAY} & {TOPIC_PWM}")
    else:
        print(f"[MQTT] Gagal terhubung, kode: {rc}")


def on_message(client, userdata, msg):
    global relay_state, pwm_value
    payload = msg.payload.decode("utf-8").strip()
    print(f"[MQTT] Pesan masuk [{msg.topic}]: {payload}")

    if msg.topic == TOPIC_RELAY:
        if payload.upper() in ("ON", "1"):
            relay_state = "ON"
        elif payload.upper() in ("OFF", "0"):
            relay_state = "OFF"
        else:
            print(f"[RELAY] Perintah tidak dikenal: {payload}")
            return
        set_relay(relay_state == "ON")
        client.publish(TOPIC_STATUS_RELAY, relay_state, qos=0)

    elif msg.topic == TOPIC_PWM:
        try:
            val = int(float(payload))
        except ValueError:
            print(f"[PWM] Nilai tidak valid: {payload}")
            return
        pwm_value = max(0, min(255, val))   # batasi 0-255
        set_led_pwm(pwm_value)
        client.publish(TOPIC_STATUS_PWM, str(pwm_value), qos=0)


def on_disconnect(client, userdata, rc):
    print(f"[MQTT] Terputus (kode: {rc}). Mencoba reconnect...")


# ================= SENSOR =================
def baca_suhu():
    """Simulasi DHT22 (ganti dengan pembacaan sensor asli jika ada)."""
    return round(27.0 + random.uniform(-1.5, 1.5), 2)


def publish_loop(client):
    while True:
        suhu = baca_suhu()
        client.publish(TOPIC_SUHU, str(suhu), qos=0)
        print(f"[SENSOR] Publish suhu: {TOPIC_SUHU} -> {suhu} °C")
        time.sleep(INTERVAL_PUBLISH)


# ================= MAIN =================
def main():
    try:  # paho-mqtt v2
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION1,
                             client_id=MQTT_CLIENT_ID, protocol=mqtt.MQTTv311)
    except AttributeError:  # paho-mqtt v1
        client = mqtt.Client(client_id=MQTT_CLIENT_ID, protocol=mqtt.MQTTv311)

    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    print(f"[MQTT] Menghubungkan ke {MQTT_BROKER}:{MQTT_PORT}...")
    client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    client.loop_start()
    time.sleep(1)

    threading.Thread(target=publish_loop, args=(client,), daemon=True).start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[MAIN] Menghentikan program...")
        client.loop_stop()
        client.disconnect()
        if GPIO_REAL:
            GPIO.cleanup()


if __name__ == "__main__":
    main()
