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
device_states = {name: "Unknown" for name in EXPECTED_DEVICES}

# MQTT client
client = mqtt.Client()

# MQTT callbacks
def on_message(client, userdata, msg):
    global device_states
    topic = msg.topic
    for name, expected_topic in EXPECTED_DEVICES.items():
        if topic == expected_topic:
            device_states[name] = "Connected"
            print(f"[MSG] {name}: Connected")

def on_connect(client, userdata, flags, rc):
    print("[MQTT] Connected.")
    for topic in EXPECTED_DEVICES.values():
        client.subscribe(topic)

client.on_connect = on_connect
client.on_message = on_message
client.connect(MQTT_BROKER, MQTT_PORT, 60)

# Start MQTT loop in a separate thread
def start_mqtt():
    client.loop_forever()

mqtt_thread = threading.Thread(target=start_mqtt)
mqtt_thread.start()

# Perform a single check for connected devices
def check_initial_connection():
    for name, topic in EXPECTED_DEVICES.items():
        client.publish("zigbee2mqtt/bridge/request/device", json.dumps({"id": name}))
    time.sleep(2)  # Wait for responses

    # Update device states based on responses
    for name in EXPECTED_DEVICES:
        if device_states[name] == "Unknown":
            device_states[name] = "No Signal"
            print(f"{name}: No Signal")

check_initial_connection()

# Dash App
app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

def get_display_state(name, label):
    state = device_states.get(name, "Unknown")
    return f"{label}: {state}"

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
    ])
], fluid=True, style={'height': '100vh'})

app.layout = html.Div([dcc.Location(id='url', refresh=False), main_layout])

@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname')]
)
def update_main_content(pathname):
    if pathname in ['/sub1', '/']:
        return html.Div([
            dbc.Row([
                dbc.Col(html.Div(get_display_state("sensor", "Door/Window")), width=3),
                dbc.Col(html.Div(get_display_state("minisensor_1", "Motion Sensor 1")), width=3),
                dbc.Col(html.Div(get_display_state("minisensor_2", "Motion Sensor 2")), width=3),
                dbc.Col(html.Div(get_display_state("alarma", "Siren")), width=3),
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

def trigger_siren(state):
    global device_states
    payload = json.dumps({"alarm": state}).lower()
    result = client.publish(f"{MQTT_TOPIC_SIREN}/set", payload)
    if result.rc == mqtt.MQTT_ERR_SUCCESS:
        device_states["alarma"] = "ON" if state else "OFF"
        print(f"[SIREN] Set to {device_states['alarma']}")
    else:
        print("[SIREN] Failed to send command.")

if __name__ == '__main__':
    app.run(debug=True)