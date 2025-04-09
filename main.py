import time
import json
import threading
from dash import Dash, html, dcc, Input, Output
import dash_bootstrap_components as dbc
import paho.mqtt.client as mqtt
import plotly.graph_objects as go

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
    print("Test")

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
        #print(f"Temperature: {temperature}, Humidity: {humidity}")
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
    # Initialize last_received timestamps for all devices
    for topic in EXPECTED_DEVICES.values():
        last_received[topic] = time.time()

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
# Add graphs to Sub-option 2 layout
@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname'), Input('interval-component', 'n_intervals')]
)
def update_main_content(pathname, _):
    if pathname == '/sub2':
        return (
            dcc.Graph(id='temperature-graph'),  # Temperature graph in main-content-1
            dcc.Graph(id='humidity-graph')     # Humidity graph in main-content-2
        )
    elif pathname in ['/sub1', '/']:
        return (
            html.Div([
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
            ]),
            html.Div()
        )
    else:
        return html.Div("Unknown Page"), html.Div()

# Callback to update the graphs
@app.callback(
    [Output('temperature-graph', 'figure'), Output('humidity-graph', 'figure')],
    [Input('interval-component', 'n_intervals')]
)
def update_graphs(_):
    # Create temperature graph with smoother updates
    temp_fig = go.Figure()
    temp_fig.add_trace(go.Scatter(x=list(range(len(temp_array))), y=temp_array, mode='lines', name='Temperature'))
    temp_fig.update_layout(
        title='Temperature Over Time',
        xaxis_title='Time (Intervals)',
        yaxis_title='Temperature (°C)',
        transition_duration=500  # Smooth transition
    )

    # Create humidity graph with smoother updates
    hum_fig = go.Figure()
    hum_fig.add_trace(go.Scatter(x=list(range(len(hum_array))), y=hum_array, mode='lines', name='Humidity'))
    hum_fig.update_layout(
        title='Humidity Over Time',
        xaxis_title='Time (Intervals)',
        yaxis_title='Humidity (%)',
        transition_duration=500  # Smooth transition
    )

    return temp_fig, hum_fig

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