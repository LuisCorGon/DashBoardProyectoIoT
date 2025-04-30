import time
import json
import threading
from dash import Dash, html, dcc, Input, Output
import dash_bootstrap_components as dbc
import paho.mqtt.client as mqtt
import tkinter as tk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# MQTT Broker Settings
MQTT_BROKER = "localhost"
MQTT_PORT = 1883

# Topics for each device
MQTT_TOPIC_DEVICES = "zigbee2mqtt/bridge/devices"
MQTT_TOPIC_SENSOR = "zigbee2mqtt/sensor"
MQTT_TOPIC_TEMP_HUM = "zigbee2mqtt/sensor_amb"
MQTT_TOPIC_SIREN = "zigbee2mqtt/alarma"
MQTT_TOPIC_MOTION_1 = "zigbee2mqtt/minisensor_1"
MQTT_TOPIC_MOTION_2 = "zigbee2mqtt/minisensor_2"

temp_array = []
hum_array = []

auto_trigger_enabled = False  # Disable auto siren triggering by default

EXPECTED_DEVICES = {
    "sensor": MQTT_TOPIC_SENSOR,
    "alarma": MQTT_TOPIC_SIREN,
    "minisensor_1": MQTT_TOPIC_MOTION_1,
    "minisensor_2": MQTT_TOPIC_MOTION_2,
    "sensor_amb": MQTT_TOPIC_TEMP_HUM
}

# States
door_state = "Closed"
siren_state = "OFF"
motion_state_1 = "Inactive"
motion_state_2 = "Inactive"

# Track last time we heard from each device
last_received = {topic: time.time() for topic in EXPECTED_DEVICES.values()}

# MQTT client
client = mqtt.Client()

# MQTT callbacks
def on_message(client, userdata, msg):
    global door_state, siren_state, motion_state_1, motion_state_2, last_received
    topic = msg.topic
    payload = json.loads(msg.payload.decode())

    last_received[topic] = time.time()
    print(f"[MSG] {topic}: {payload}")

    if topic == MQTT_TOPIC_SENSOR and "contact" in payload:
        door_state = "Closed" if payload["contact"] else "Open"
        trigger_siren(door_state == "Open")

    elif topic == MQTT_TOPIC_MOTION_1 and "occupancy" in payload:
        motion_state_1 = "Active" if payload["occupancy"] else "Inactive"
        trigger_siren(motion_state_1 == "Active")

    elif topic == MQTT_TOPIC_MOTION_2 and "occupancy" in payload:
        motion_state_2 = "Active" if payload["occupancy"] else "Inactive"
        trigger_siren(motion_state_2 == "Active")

    elif topic == MQTT_TOPIC_SIREN and "alarm" in payload:
        siren_state = "ON" if payload["alarm"] else "OFF"

    elif topic == MQTT_TOPIC_TEMP_HUM and "temperature" in payload and "humidity" in payload:
        temperature = payload.get("temperature", "N/A")
        humidity = payload.get("humidity", "N/A")
        temp_array.append(temperature)
        hum_array.append(humidity)

def on_connect(client, userdata, flags, rc):
    print("[MQTT] Connected.")
    for topic in EXPECTED_DEVICES.values():
        client.subscribe(topic)
    client.subscribe(MQTT_TOPIC_DEVICES)

def on_device_response(client, userdata, msg):
    devices = json.loads(msg.payload.decode())
    for dev in devices:
        topic = f"zigbee2mqtt/{dev['friendly_name']}"
        if topic in last_received:
            last_received[topic] = time.time()

client.on_connect = on_connect
client.on_message = on_message
client.message_callback_add(MQTT_TOPIC_DEVICES, on_device_response)
client.connect(MQTT_BROKER, MQTT_PORT, 60)

def trigger_siren(state):
    global siren_state
    payload = json.dumps({"alarm": state}).lower()
    result = client.publish(f"{MQTT_TOPIC_SIREN}/set", payload)
    if result.rc == mqtt.MQTT_ERR_SUCCESS:
        siren_state = "ON" if state else "OFF"

# MQTT loop thread
def start_mqtt():
    print("[MQTT] Loop started.")
    client.loop_forever()

mqtt_thread = threading.Thread(target=start_mqtt)
mqtt_thread.start()

# Check initial connection status of devices
def check_initial_connection():
    global last_received
    for topic in EXPECTED_DEVICES.values():
        last_received[topic] = time.time()

check_initial_connection()

# Tkinter Application for Real-Time Graphs
root = tk.Tk()
root.title("Real-Time Graphs")

# Create frames for temperature and humidity graphs
temp_frame = tk.Frame(root)
temp_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

hum_frame = tk.Frame(root)
hum_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

# Initialize temperature and humidity plots
temp_fig = Figure(figsize=(5, 4), dpi=100)
temp_ax = temp_fig.add_subplot(111)
temp_ax.set_title("Temperature Over Time")
temp_ax.set_xlabel("Time")
temp_ax.set_ylabel("Temperature (°C)")

hum_fig = Figure(figsize=(5, 4), dpi=100)
hum_ax = hum_fig.add_subplot(111)
hum_ax.set_title("Humidity Over Time")
hum_ax.set_xlabel("Time")
hum_ax.set_ylabel("Humidity (%)")

# Embed temperature plot in Tkinter
temp_canvas = FigureCanvasTkAgg(temp_fig, master=temp_frame)
temp_canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

# Embed humidity plot in Tkinter
hum_canvas = FigureCanvasTkAgg(hum_fig, master=hum_frame)
hum_canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

# Function to update the graphs
def update_graphs():
    global temp_array, hum_array

    # Update temperature plot
    temp_ax.clear()
    temp_ax.plot(range(len(temp_array)), temp_array, label="Temperature")
    temp_ax.set_title("Temperature Over Time")
    temp_ax.set_xlabel("Time")
    temp_ax.set_ylabel("Temperature (°C)")
    temp_ax.legend()
    temp_canvas.draw()

    # Update humidity plot
    hum_ax.clear()
    hum_ax.plot(range(len(hum_array)), hum_array, label="Humidity")
    hum_ax.set_title("Humidity Over Time")
    hum_ax.set_xlabel("Time")
    hum_ax.set_ylabel("Humidity (%)")
    hum_ax.legend()
    hum_canvas.draw()

    # Schedule the next update
    root.after(1000, update_graphs)  # Update every 1 second

# Start updating the graphs
update_graphs()

# Run the Tkinter main loop
root.mainloop()