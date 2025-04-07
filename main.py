import time
import json
import threading
from dash import Dash, html, dcc, Input, Output
import dash_bootstrap_components as dbc
import paho.mqtt.client as mqtt

# MQTT Broker Settings
MQTT_BROKER = "localhost"
MQTT_PORT = 1883

# Topics for each device
MQTT_TOPIC_SENSOR = "zigbee2mqtt/sensor"
MQTT_TOPIC_SIREN = "zigbee2mqtt/alarma"
MQTT_TOPIC_MOTION_1 = "zigbee2mqtt/minisensor_1"
MQTT_TOPIC_MOTION_2 = "zigbee2mqtt/minisensor_2"

EXPECTED_DEVICES = {
    "sensor": MQTT_TOPIC_SENSOR,
    "alarma": MQTT_TOPIC_SIREN,
    "minisensor_1": MQTT_TOPIC_MOTION_1,
    "minisensor_2": MQTT_TOPIC_MOTION_2
}

# States
door_state = "Closed"
siren_state = "OFF"
motion_state_1 = "Inactive"
motion_state_2 = "Inactive"

# Track last time we heard from each device
last_received = {topic: time.time() for topic in EXPECTED_DEVICES.values()}
PING_INTERVAL = 5  # seconds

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

def on_connect(client, userdata, flags, rc):
    print("[MQTT] Connected.")
    for topic in EXPECTED_DEVICES.values():
        client.subscribe(topic)

def on_publish(client, userdata, mid):
    print(f"[MQTT] Message {mid} published.")

client.on_connect = on_connect
client.on_message = on_message
#client.on_publish = on_publish

client.connect(MQTT_BROKER, MQTT_PORT, 60)

def trigger_siren(state):
    global siren_state
    payload = json.dumps({"alarm": state}).lower()
    result = client.publish(f"{MQTT_TOPIC_SIREN}/set", payload)
    if result.rc == mqtt.MQTT_ERR_SUCCESS:
        siren_state = "ON" if state else "OFF"
        print(f"[SIREN] Set to {siren_state}")
    else:
        print("[SIREN] Failed to send command.")

# MQTT loop thread
def start_mqtt():
    print("[MQTT] Loop started.")
    client.loop_forever()

mqtt_thread = threading.Thread(target=start_mqtt)
mqtt_thread.start()

# Check initial connection status of devices
def check_initial_connection():
    for name, topic in EXPECTED_DEVICES.items():
        client.publish("zigbee2mqtt/bridge/request/device", json.dumps({"id": name}))
        time.sleep(1)  # Give some time for the device to respond

check_initial_connection()

# Periodically send ping requests to all devices
def ping_devices_loop():
    while True:
        for name in EXPECTED_DEVICES:
            client.publish("zigbee2mqtt/bridge/request/device", json.dumps({"id": name}))
        time.sleep(PING_INTERVAL)

ping_thread = threading.Thread(target=ping_devices_loop)
ping_thread.start()

# Dash App
app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

def get_display_state(topic, label, current_state):
    now = time.time()
    last = last_received.get(topic, now)
    diff = now - last

    if diff > PING_INTERVAL * 2:
        return f"{label}: No Signal"
    return f"{label}: {current_state}"

main_layout = dbc.Container([
    dbc.Row([
        dbc.Col(dbc.Nav([
            dbc.NavItem(dcc.Link("Sub-option 1", href="/sub1", className="nav-link")),
            dbc.NavItem(dcc.Link("Sub-option 2", href="/sub2", className="nav-link")),
        ], vertical=True, pills=True), width=2, style={'backgroundColor': '#ddd', 'height': '100vh'}),
        dbc.Col([
            html.Div(id='main-content-1', style={'backgroundColor': '#ddd', 'height': '50vh', 'marginBottom': '10px'}),
            html.Div(id='main-content-2', style={'backgroundColor': '#ddd', 'height': '50vh'}),
        ], width=10),
    ]),
    dcc.Interval(id='interval-component', interval=PING_INTERVAL * 1000, n_intervals=0)
], fluid=True, style={'height': '100vh'})

app.layout = html.Div([dcc.Location(id='url', refresh=False), main_layout])

@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname'), Input('interval-component', 'n_intervals')]
)
def update_main_content(pathname, _):
    if pathname in ['/sub1', '/']:
        return html.Div([
            dbc.Row([
                dbc.Col(html.Div(get_display_state(MQTT_TOPIC_SENSOR, "Door/Window", door_state)), width=3),
                dbc.Col(html.Div(get_display_state(MQTT_TOPIC_MOTION_1, "Motion Sensor 1", motion_state_1)), width=3),
                dbc.Col(html.Div(get_display_state(MQTT_TOPIC_MOTION_2, "Motion Sensor 2", motion_state_2)), width=3),
                dbc.Col(html.Div(get_display_state(MQTT_TOPIC_SIREN, "Siren", siren_state)), width=3),
            ]),
            html.Div([
                html.Button('Start Siren', id='start-siren-button', n_clicks=0),
                html.Button('Stop Siren', id='stop-siren-button', n_clicks=0, style={'marginTop': '10px'})
            ], style={'marginTop': '10px'})
        ]), html.Div()
    elif pathname == '/sub2':
        return html.Div("Content for Sub-option 2"), html.Div()
    else:
        return html.Div("Unknown Page"), html.Div()

@app.callback(
    Output('start-siren-button', 'n_clicks'),
    [Input('start-siren-button', 'n_clicks')]
)
def start_siren(n_clicks):
    if n_clicks > 0:
        trigger_siren(True)
    return 0

@app.callback(
    Output('stop-siren-button', 'n_clicks'),
    [Input('stop-siren-button', 'n_clicks')]
)
def stop_siren(n_clicks):
    if n_clicks > 0:
        trigger_siren(False)
    return 0

if __name__ == '__main__':
    app.run(debug=True)