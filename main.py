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

# Global variables to store the door and siren states
door_state = "Closed"
siren_state = "OFF"

# Callback when a message is received
def on_message(client, userdata, msg):
    global door_state, siren_state
    payload = json.loads(msg.payload.decode())
    print(f"Received message on topic {msg.topic}: {payload}")

    # Extract the 'contact' state (True = Closed, False = Open)
    if "contact" in payload:
        door_state = "Closed" if payload["contact"] else "Open"
        print(f"Door/Window State: {door_state}")

        # Publish to the siren topic if the door is open
        if door_state == "Open":
            siren_payload = json.dumps({"alarm": True}).lower()
            result = client.publish(MQTT_TOPIC_SIREN, siren_payload)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"Published to siren: {siren_payload}")
                siren_state = "ON"
            else:
                print(f"Failed to publish to siren: {siren_payload}")
        else:
            siren_payload = json.dumps({"alarm": False}).lower()
            result = client.publish(MQTT_TOPIC_SIREN, siren_payload)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                print(f"Published to siren: {siren_payload}")
                siren_state = "OFF"
            else:
                print(f"Failed to publish to siren: {siren_payload}")

# Callback when connected to MQTT broker
def on_connect(client, userdata, flags, rc):
    print("Connected to MQTT Broker!")
    client.subscribe(MQTT_TOPIC_SENSOR)
    client.subscribe(MQTT_TOPIC_DEVICES)  # Subscribe to devices topic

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
                        html.Button('Start Siren', id='start-siren-button', n_clicks=0)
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
    door_icon = "closed_door.png" if door_state == "Closed" else "open_door.png"
    if pathname == '/sub1' or pathname == '/':
        return html.Div([
            html.Img(src=door_icon, style={'width': '100px', 'height': '100px'}),
            html.Div(f"Door/Window State: {door_state}"),
            html.Div(f"Siren State: {siren_state}")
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
        siren_payload = json.dumps({"alarm": True}).lower()
        result = client.publish(MQTT_TOPIC_SIREN, siren_payload)
        if result.rc == mqtt.MQTT_ERR_SUCCESS:
            print(f"Manually started siren: {siren_payload}")
        else:
            print(f"Failed to manually start siren: {siren_payload}")
    return 0

if __name__ == '__main__':
    app.run(debug=True)