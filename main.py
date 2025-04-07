import time
from dash import Dash, html, dcc, Input, Output
import dash_bootstrap_components as dbc
import paho.mqtt.client as mqtt
import json
import threading

# MQTT Broker Settings
MQTT_BROKER = "localhost"
MQTT_PORT = 1883
MQTT_TOPIC_SENSOR = "zigbee2mqtt/sensor"
MQTT_TOPIC_SIREN = "zigbee2mqtt/alarma"
MQTT_TOPIC_DEVICES = "zigbee2mqtt/bridge/devices"
MQTT_TOPIC_MOTION_1 = "zigbee2mqtt/minisensor_1"
MQTT_TOPIC_MOTION_2 = "zigbee2mqtt/minisensor_2"

# Track device presence and state
EXPECTED_DEVICES = {
    "sensor": MQTT_TOPIC_SENSOR,
    "alarma": MQTT_TOPIC_SIREN,
    "minisensor_1": MQTT_TOPIC_MOTION_1,
    "minisensor_2": MQTT_TOPIC_MOTION_2
}

door_state = "Closed"
siren_state = "OFF"
motion_state_1 = "Inactive"
motion_state_2 = "Inactive"

last_received = {
    MQTT_TOPIC_SENSOR: time.time(),
    MQTT_TOPIC_MOTION_1: time.time(),
    MQTT_TOPIC_MOTION_2: time.time(),
    MQTT_TOPIC_SIREN: time.time()
}

device_presence = {name: False for name in EXPECTED_DEVICES}
NO_SIGNAL_THRESHOLD = 10  # seconds

# Handle incoming MQTT messages
def on_message(client, userdata, msg):
    global door_state, siren_state, motion_state_1, motion_state_2, last_received
    payload = json.loads(msg.payload.decode())
    last_received[msg.topic] = time.time()
    print(f"Received message on topic {msg.topic}: {payload}")

    if msg.topic == MQTT_TOPIC_SENSOR and "contact" in payload:
        door_state = "Closed" if payload["contact"] else "Open"
        trigger_siren(door_state == "Open")
    elif msg.topic == MQTT_TOPIC_MOTION_1 and "occupancy" in payload:
        motion_state_1 = "Active" if payload["occupancy"] else "Inactive"
        trigger_siren(motion_state_1 == "Active")
    elif msg.topic == MQTT_TOPIC_MOTION_2 and "occupancy" in payload:
        motion_state_2 = "Active" if payload["occupancy"] else "Inactive"
        trigger_siren(motion_state_2 == "Active")
    elif msg.topic == MQTT_TOPIC_SIREN and "alarm" in payload:
        siren_state = "ON" if payload["alarm"] else "OFF"
        print(f"Siren reported state: {siren_state}")

def trigger_siren(state):
    global siren_state
    siren_payload = json.dumps({"alarm": state}).lower()
    result = client.publish(f"{MQTT_TOPIC_SIREN}/set", siren_payload)
    if result.rc == mqtt.MQTT_ERR_SUCCESS:
        print(f"Published to siren: {siren_payload}")
    else:
        print(f"Failed to publish to siren: {siren_payload}")

def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT Broker!")
    client.subscribe(MQTT_TOPIC_SENSOR)
    client.subscribe(MQTT_TOPIC_DEVICES)
    client.subscribe(MQTT_TOPIC_MOTION_1)
    client.subscribe(MQTT_TOPIC_MOTION_2)
    client.subscribe(MQTT_TOPIC_SIREN)

def on_devices_message(client, userdata, msg):
    global device_presence, last_received
    devices = json.loads(msg.payload.decode())
    found_names = [d['friendly_name'] for d in devices]

    print("Connected Zigbee devices:")
    for device in devices:
        print(f"- {device['friendly_name']}")

    for name, topic in EXPECTED_DEVICES.items():
        if name in found_names:
            device_presence[name] = True
        else:
            device_presence[name] = False
            last_received[topic] = 0  # Trigger 'No Signal'

def on_publish(client, userdata, mid):
    print(f"Message {mid} published.")

# MQTT Setup
client = mqtt.Client()
client.on_connect = on_connect
client.on_message = on_message
#client.on_publish = on_publish
client.message_callback_add(MQTT_TOPIC_DEVICES, on_devices_message)
client.connect(MQTT_BROKER, MQTT_PORT, 60)

def start_mqtt():
    print("Listening for sensor updates...")
    client.loop_forever()

def check_devices_loop():
    while True:
        client.publish("zigbee2mqtt/bridge/request/devices", "")
        time.sleep(5)

mqtt_thread = threading.Thread(target=start_mqtt)
mqtt_thread.start()

device_check_thread = threading.Thread(target=check_devices_loop)
device_check_thread.start()

# Dash App
app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

def get_display_state(topic, label, current_state):
    now = time.time()
    time_diff = now - last_received.get(topic, 0)

    for name, dev_topic in EXPECTED_DEVICES.items():
        if dev_topic == topic and not device_presence.get(name, False):
            return f"{label}: No Signal (Not Found)"

    if time_diff > NO_SIGNAL_THRESHOLD:
        minutes = int(time_diff // 60)
        seconds = int(time_diff % 60)
        return f"{label}: No Signal ({minutes}m {seconds}s ago)"
    return f"{label}: {current_state}"

# Layout
main_layout = dbc.Container(
    [
        dbc.Row([
            dbc.Col(
                dbc.Nav([
                    dbc.NavItem(dcc.Link("Sub-option 1", href="/sub1", className="nav-link")),
                    dbc.NavItem(dcc.Link("Sub-option 2", href="/sub2", className="nav-link")),
                ], vertical=True, pills=True),
                width=2,
                style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '100vh'}
            ),
            dbc.Col([
                html.Div(id='main-content-1', style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh', 'marginBottom': '10px'}),
                html.Div(id='main-content-2', style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh'}),
            ], width=10),
        ]),
        dcc.Interval(id='interval-component', interval=5*1000, n_intervals=0)
    ],
    fluid=True,
    style={'height': '100vh'}
)

app.layout = html.Div([dcc.Location(id='url', refresh=False), main_layout])

# Callbacks
@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname'), Input('interval-component', 'n_intervals')]
)
def update_main_content(pathname, n_intervals):
    if pathname == '/sub1' or pathname == '/':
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
        return html.Div("Content for Sub-option 1"), html.Div()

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
