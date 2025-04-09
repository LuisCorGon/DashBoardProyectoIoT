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
MQTT_TOPIC_DEVICES = "zigbee2mqtt/bridge/devices"
MQTT_TOPIC_SENSOR = "zigbee2mqtt/sensor"
MQTT_TOPIC_SIREN = "zigbee2mqtt/alarma"
MQTT_TOPIC_MOTION_1 = "zigbee2mqtt/minisensor_1"
MQTT_TOPIC_MOTION_2 = "zigbee2mqtt/minisensor_2"

auto_trigger_enabled = False  # Disable auto siren triggering by default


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

# MQTT client
client = mqtt.Client()

# MQTT callbacks
def on_message(client, userdata, msg):
    global door_state, siren_state, motion_state_1, motion_state_2, last_received
    topic = msg.topic
    payload = json.loads(msg.payload.decode())

    # Ignore updates for devices marked as "No Signal"
    if last_received.get(topic, 0) == 0:
        return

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
        #print(f"[SIREN] Set to {siren_state}")
    #else:
        #print("[SIREN] Failed to send command.")

# MQTT loop thread
def start_mqtt():
    print("[MQTT] Loop started.")
    client.loop_forever()

mqtt_thread = threading.Thread(target=start_mqtt)
mqtt_thread.start()

# Check initial connection status of devices
def check_initial_connection():
    global last_received, door_state, siren_state, motion_state_1, motion_state_2
    response_received = {topic: False for topic in EXPECTED_DEVICES.values()}

    def on_temp_message(client, userdata, msg):
        topic = msg.topic
        if topic in response_received:
            response_received[topic] = True
            last_received[topic] = time.time()

    # Temporarily override the on_message callback
    original_on_message = client.on_message
    client.on_message = on_temp_message

    # Publish requests to check device existence
    for name, topic in EXPECTED_DEVICES.items():
        client.publish("zigbee2mqtt/bridge/request/device", json.dumps({"id": name}))

    # Wait for responses with a timeout
    timeout = 5  # seconds
    start_time = time.time()
    while time.time() - start_time < timeout:
        if all(response_received.values()):
            break
        time.sleep(0.1)

    # Restore the original on_message callback
    client.on_message = original_on_message

    # Mark topics with no response as "No Signal"
    for topic, received in response_received.items():
        if not received:
            last_received[topic] = 0  # Mark as "No Signal"
            if topic == MQTT_TOPIC_SENSOR:
                door_state = "No Signal"
            elif topic == MQTT_TOPIC_SIREN:
                siren_state = "No Signal"
            elif topic == MQTT_TOPIC_MOTION_1:
                motion_state_1 = "No Signal"
            elif topic == MQTT_TOPIC_MOTION_2:
                motion_state_2 = "No Signal"

check_initial_connection()

# Dash App
app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

# Add this back to the layout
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
    dcc.Interval(id='interval-component', interval=5000, n_intervals=0)  # Trigger every 5 seconds
], fluid=True, style={'height': '100vh'})

app.layout = html.Div([dcc.Location(id='url', refresh=False), main_layout])

# Update the callback to include the interval component
@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname'), Input('interval-component', 'n_intervals')]
)
def update_main_content(pathname, _):
    if pathname in ['/sub1', '/']:
        return html.Div([
            dbc.Row([
                dbc.Col(html.Div(f"Door/Window: {door_state}"), width=3),
                dbc.Col(html.Div(f"Motion Sensor 1: {motion_state_1}"), width=3),
                dbc.Col(html.Div(f"Motion Sensor 2: {motion_state_2}"), width=3),
                dbc.Col(html.Div(f"Siren: {siren_state}"), width=3),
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
    if siren_state == "No Signal":
        return 0  # Do nothing if the siren has no signal
    if n_clicks > 0:
        trigger_siren(True)
    return 0

@app.callback(
    Output('stop-siren-button', 'n_clicks'),
    [Input('stop-siren-button', 'n_clicks')]
)
def stop_siren(n_clicks):
    if siren_state == "No Signal":
        return 0  # Do nothing if the siren has no signal
    if n_clicks > 0:
        trigger_siren(False)
    return 0

if __name__ == '__main__':
    app.run(debug=True)