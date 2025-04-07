import time
import json
import threading
from dash import Dash, html, dcc, Input, Output
import dash_bootstrap_components as dbc
import paho.mqtt.client as mqtt

# MQTT Broker Settings
MQTT_BROKER = "localhost"
MQTT_PORT = 1883
MQTT_TOPIC_SENSOR = "zigbee2mqtt/sensor"
MQTT_TOPIC_SIREN = "zigbee2mqtt/alarma"
MQTT_TOPIC_DEVICES = "zigbee2mqtt/bridge/devices"
MQTT_TOPIC_MOTION_1 = "zigbee2mqtt/minisensor_1"
MQTT_TOPIC_MOTION_2 = "zigbee2mqtt/minisensor_2"

# Global state
door_state = "Unknown"
siren_state = "Unknown"
motion_state_1 = "Unknown"
motion_state_2 = "Unknown"

last_received = {
    MQTT_TOPIC_SENSOR: 0,
    MQTT_TOPIC_SIREN: 0,
    MQTT_TOPIC_MOTION_1: 0,
    MQTT_TOPIC_MOTION_2: 0
}

device_presence = {
    "sensor": False,
    "alarma": False,
    "minisensor_1": False,
    "minisensor_2": False
}

EXPECTED_DEVICES = {
    "sensor": MQTT_TOPIC_SENSOR,
    "alarma": MQTT_TOPIC_SIREN,
    "minisensor_1": MQTT_TOPIC_MOTION_1,
    "minisensor_2": MQTT_TOPIC_MOTION_2
}

NO_SIGNAL_THRESHOLD = 2 * 60  # 2 minutes

# MQTT callbacks
def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT Broker!")
    client.subscribe(MQTT_TOPIC_SENSOR)
    client.subscribe(MQTT_TOPIC_DEVICES)
    client.subscribe(MQTT_TOPIC_MOTION_1)
    client.subscribe(MQTT_TOPIC_MOTION_2)
    client.subscribe(MQTT_TOPIC_SIREN)

def on_message(client, userdata, msg):
    global door_state, siren_state, motion_state_1, motion_state_2
    payload = json.loads(msg.payload.decode())
    last_received[msg.topic] = time.time()
    print(f"Received on {msg.topic}: {payload}")

    if msg.topic == MQTT_TOPIC_SENSOR and "contact" in payload:
        door_state = "Closed" if payload["contact"] else "Open"
        if door_state == "Open":
            trigger_siren(True)
        else:
            trigger_siren(False)

    elif msg.topic == MQTT_TOPIC_MOTION_1 and "occupancy" in payload:
        motion_state_1 = "Active" if payload["occupancy"] else "Inactive"
        if motion_state_1 == "Active":
            trigger_siren(True)

    elif msg.topic == MQTT_TOPIC_MOTION_2 and "occupancy" in payload:
        motion_state_2 = "Active" if payload["occupancy"] else "Inactive"
        if motion_state_2 == "Active":
            trigger_siren(True)

    elif msg.topic == MQTT_TOPIC_SIREN and "alarm" in payload:
        siren_state = "ON" if payload["alarm"] else "OFF"

def on_devices_message(client, userdata, msg):
    global device_presence
    devices = json.loads(msg.payload.decode())
    print("Devices received:")
    for d in devices:
        name = d.get("friendly_name")
        if name in device_presence:
            device_presence[name] = True
        print(f"- {name}")

def trigger_siren(state):
    global siren_state
    payload = json.dumps({"alarm": state}).lower()
    client.publish(f"{MQTT_TOPIC_SIREN}/set", payload)
    siren_state = "ON" if state else "OFF"

#def on_publish(client, userdata, mid):
#    print(f"Message {mid} published")

# MQTT setup
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message
#client.on_publish = on_publish
client.message_callback_add(MQTT_TOPIC_DEVICES, on_devices_message)
client.connect(MQTT_BROKER, MQTT_PORT, 60)

# MQTT loop
def start_mqtt():
    print("MQTT loop started")
    client.loop_forever()
threading.Thread(target=start_mqtt).start()

# Ping for device presence
def check_devices_loop():
    while True:
        for key in device_presence:
            device_presence[key] = False
        client.publish("zigbee2mqtt/bridge/request/devices", "")
        time.sleep(30)
threading.Thread(target=check_devices_loop).start()

# Dash app
app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

app.layout = html.Div([
    dcc.Location(id='url'),
    dcc.Interval(id='interval', interval=5*1000, n_intervals=0),
    dbc.Container([
        dbc.Row([
            dbc.Col([
                dbc.Nav([
                    dbc.NavItem(dcc.Link("Status", href="/", className="nav-link")),
                ], vertical=True, pills=True)
            ], width=2),
            dbc.Col([
                html.Div(id='main-content')
            ], width=10)
        ])
    ])
])

def get_display_state(topic, label, current_state):
    now = time.time()
    time_diff = now - last_received.get(topic, 0)
    for name, dev_topic in EXPECTED_DEVICES.items():
        if dev_topic == topic and not device_presence.get(name, False):
            return f"{label}: No Signal (Device not found)"
    if time_diff > NO_SIGNAL_THRESHOLD:
        mins = int(time_diff // 60)
        secs = int(time_diff % 60)
        return f"{label}: No Signal ({mins}m {secs}s ago)"
    return f"{label}: {current_state}"

@app.callback(
    Output('main-content', 'children'),
    [Input('url', 'pathname'), Input('interval', 'n_intervals')]
)
def display_main(path, n):
    return html.Div([
        dbc.Row([
            dbc.Col(html.Div(get_display_state(MQTT_TOPIC_SENSOR, "Door", door_state)), width=3),
            dbc.Col(html.Div(get_display_state(MQTT_TOPIC_MOTION_1, "Motion 1", motion_state_1)), width=3),
            dbc.Col(html.Div(get_display_state(MQTT_TOPIC_MOTION_2, "Motion 2", motion_state_2)), width=3),
            dbc.Col(html.Div(get_display_state(MQTT_TOPIC_SIREN, "Siren", siren_state)), width=3)
        ]),
        html.Br(),
        html.Div([
            html.Button("Start Siren", id="start-siren", n_clicks=0),
            html.Button("Stop Siren", id="stop-siren", n_clicks=0, style={"marginLeft": "10px"})
        ])
    ])

@app.callback(Output("start-siren", "n_clicks"), [Input("start-siren", "n_clicks")])
def start_siren(n):
    if n > 0:
        trigger_siren(True)
    return 0

@app.callback(Output("stop-siren", "n_clicks"), [Input("stop-siren", "n_clicks")])
def stop_siren(n):
    if n > 0:
        trigger_siren(False)
    return 0

if __name__ == '__main__':
    app.run(debug=True)
