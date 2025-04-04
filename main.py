from dash import Dash, html, dcc, Input, Output, State
import dash_bootstrap_components as dbc
import paho.mqtt.client as mqtt
import json
import threading

# MQTT Broker Settings
MQTT_BROKER = "localhost"  # Change if Mosquitto runs on another machine
MQTT_PORT = 1883
MQTT_TOPIC_SENSOR = "zigbee2mqtt/sensor"  # Replace with your sensor topic
MQTT_TOPIC_SIREN = "zigbee2mqtt/alarma"  # Replace with your siren topic
MQTT_TOPIC_DEVICES = "zigbee2mqtt/bridge/devices"  # Topic to get connected devices
MQTT_TOPIC_MOTION_1 = "zigbee2mqtt/minisensor_1"  # Motion sensor 1 topic
MQTT_TOPIC_MOTION_2 = "zigbee2mqtt/minisensor_2"  # Motion sensor 2 topic

# Global variables to store the door, siren, and motion sensor states
door_state = "Closed"
siren_state = "OFF"
motion_state_1 = "Inactive"
motion_state_2 = "Inactive"

# Callback when a message is received
def on_message(client, userdata, msg):
    global door_state, siren_state, motion_state_1, motion_state_2
    payload = json.loads(msg.payload.decode())
    print(f"Received message on topic {msg.topic}: {payload}")

    if msg.topic == MQTT_TOPIC_SENSOR:
        if "contact" in payload:
            door_state = "Closed" if payload["contact"] else "Open"
            print(f"Door/Window State: {door_state}")
            if door_state == "Open":
                trigger_siren(True)
            else:
                trigger_siren(False)
    elif msg.topic == MQTT_TOPIC_MOTION_1:
        if "occupancy" in payload:
            motion_state_1 = "Active" if payload["occupancy"] else "Inactive"
            print(f"Motion Sensor 1 State: {motion_state_1}")
            if motion_state_1 == "Active":
                trigger_siren(True)
            else:
                trigger_siren(False)
    elif msg.topic == MQTT_TOPIC_MOTION_2:
        if "occupancy" in payload:
            motion_state_2 = "Active" if payload["occupancy"] else "Inactive"
            print(f"Motion Sensor 2 State: {motion_state_2}")
            if motion_state_2 == "Active":
                trigger_siren(True)
            else:
                trigger_siren(False)

def trigger_siren(state):
    global siren_state
    siren_payload = json.dumps({"alarm": state}).lower()
    result = client.publish(f"{MQTT_TOPIC_SIREN}/set", siren_payload)
    if result.rc == mqtt.MQTT_ERR_SUCCESS:
        siren_state = "ON" if state else "OFF"
        print(f"Published to siren: {siren_payload}")
    else:
        print(f"Failed to publish to siren: {siren_payload}")

# Callback when connected to MQTT broker
def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT Broker!")
    client.subscribe(MQTT_TOPIC_SENSOR)
    client.subscribe(MQTT_TOPIC_DEVICES)  # Subscribe to devices topic
    client.subscribe(MQTT_TOPIC_MOTION_1)  # Subscribe to motion sensor 1
    client.subscribe(MQTT_TOPIC_MOTION_2)  # Subscribe to motion sensor 2

# Callback for devices messages
def on_devices_message(client, userdata, msg):
    devices = json.loads(msg.payload.decode())
    print("Connected Zigbee devices:")
    for device in devices:
        print(f"- {device['friendly_name']}")

def on_publish(client, userdata, mid):
    print(f"Message {mid} has been published.")

# Connect to MQTT
client = mqtt.Client()
client.on_message = on_message
client.on_connect = on_connect
client.on_publish = on_publish
client.message_callback_add(MQTT_TOPIC_DEVICES, on_devices_message)
client.connect(MQTT_BROKER, MQTT_PORT, 60)

# Start MQTT client in a separate thread
def start_mqtt():
    print("Listening for sensor updates...")
    client.loop_forever()

mqtt_thread = threading.Thread(target=start_mqtt)
mqtt_thread.start()

# Add buttons to manually start and stop the siren
app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

# Layout for the main screen with sidebar
main_layout = dbc.Container(
    [
        dbc.Row(
            [
                dbc.Col(
                    dbc.Nav(
                        [
                            dbc.NavItem(dcc.Link("Sub-option 1", href="/sub1", className="nav-link")),
                            dbc.NavItem(dcc.Link("Sub-option 2", href="/sub2", className="nav-link")),
                        ],
                        vertical=True,
                        pills=True,
                    ),
                    width=2,
                    style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '100vh'}
                ),
                dbc.Col(
                    [
                        html.Div(id='main-content-1',
                                 style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh',
                                        'marginBottom': '10px'}),
                        html.Div(id='main-content-2',
                                 style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh'}),
                    ],
                    width=10
                ),
            ],
        ),
        dcc.Interval(id='interval-component', interval=1*1000, n_intervals=0)  # Update every second
    ],
    fluid=True,
    style={'height': '100vh'}
)

# Define the app layout
app.layout = html.Div([dcc.Location(id='url', refresh=False), main_layout])

# Callback to update the main content based on the URL and interval
@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname'), Input('interval-component', 'n_intervals')]
)
def update_main_content(pathname, n_intervals):
    if pathname == '/sub1' or pathname == '/':
        return html.Div([
            dbc.Row([
                dbc.Col(html.Div(f"Door/Window State: {door_state}"), width=3),
                dbc.Col(html.Div(f"Motion Sensor 1 State: {motion_state_1}"), width=3),
                dbc.Col(html.Div(f"Motion Sensor 2 State: {motion_state_2}"), width=3),
                dbc.Col(html.Div(f"Siren State: {siren_state}"), width=3)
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

# Callback to start the siren manually
@app.callback(
    Output('start-siren-button', 'n_clicks'),
    [Input('start-siren-button', 'n_clicks')]
)
def start_siren(n_clicks):
    if n_clicks > 0:
        trigger_siren(True)
    return 0

# Callback to stop the siren manually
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