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
MQTT_TOPIC_TEMP_HUM = "zigbee2mqtt/sensor_amb"

# Data arrays for temperature and humidity
temp_array = []
hum_array = []

# States for Sub-option 1
door_state = "Closed"
siren_state = "OFF"
motion_state_1 = "Inactive"
motion_state_2 = "Inactive"

# MQTT client
client = mqtt.Client()

# MQTT callbacks
def on_message(client, userdata, msg):
    global door_state, siren_state, motion_state_1, motion_state_2, temp_array, hum_array
    topic = msg.topic
    payload = json.loads(msg.payload.decode())

    if topic == MQTT_TOPIC_TEMP_HUM and "temperature" in payload and "humidity" in payload:
        temperature = payload.get("temperature", "N/A")
        humidity = payload.get("humidity", "N/A")
        temp_array.append(temperature)
        hum_array.append(humidity)

def on_connect(client, userdata, flags, rc):
    print("[MQTT] Connected.")
    client.subscribe(MQTT_TOPIC_TEMP_HUM)

client.on_connect = on_connect
client.on_message = on_message
client.connect(MQTT_BROKER, MQTT_PORT, 60)

# Start MQTT loop in a separate thread
def start_mqtt():
    print("[MQTT] Loop started.")
    client.loop_forever()

mqtt_thread = threading.Thread(target=start_mqtt)
mqtt_thread.start()

# Dash App
app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

# Layout for the Dash app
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
    dcc.Interval(id='interval-component', interval=1000, n_intervals=0)  # Trigger every second
], fluid=True, style={'height': '100vh'})

app.layout = html.Div([dcc.Location(id='url', refresh=False), main_layout])

# Callback to update the main content
@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname')]
)
def update_main_content(pathname):
    if pathname == '/sub2':
        return (
            dcc.Graph(
                id='temperature-graph',
                config={'displayModeBar': False},
                style={'height': '100%'},
                animate=True,
                figure={
                    "data": [
                        {"x": [], "y": [], "type": "scatter", "mode": "lines", "name": "Temperature"}
                    ],
                    "layout": {
                        "title": "Temperature Over Time",
                        "xaxis": {"title": "Time"},
                        "yaxis": {"title": "Temperature (°C)"},
                    }
                }
            ),
            dcc.Graph(
                id='humidity-graph',
                config={'displayModeBar': False},
                style={'height': '100%'},
                animate=True,
                figure={
                    "data": [
                        {"x": [], "y": [], "type": "scatter", "mode": "lines", "name": "Humidity"}
                    ],
                    "layout": {
                        "title": "Humidity Over Time",
                        "xaxis": {"title": "Time"},
                        "yaxis": {"title": "Humidity (%)"},
                    }
                }
            )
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

# Callback to update the graphs with real-time data
@app.callback(
    [Output('temperature-graph', 'extendData'), Output('humidity-graph', 'extendData')],
    [Input('interval-component', 'n_intervals')]
)
def update_graphs(_):
    if len(temp_array) > 0 and len(hum_array) > 0:
        return (
            {
                "x": [[len(temp_array) - 1]],  # Append the new x value
                "y": [[temp_array[-1]]]       # Append the new y value
            },
            {
                "x": [[len(hum_array) - 1]],  # Append the new x value
                "y": [[hum_array[-1]]]       # Append the new y value
            }
        )
    return None, None  # Return None if no new data

@app.callback(
    Output('start-siren-button', 'n_clicks'),
    [Input('start-siren-button', 'n_clicks')]
)
def start_siren(n_clicks):
    if n_clicks > 0:
        print("Siren started")
    return 0

@app.callback(
    Output('stop-siren-button', 'n_clicks'),
    [Input('stop-siren-button', 'n_clicks')]
)
def stop_siren(n_clicks):
    if n_clicks > 0:
        print("Siren stopped")
    return 0

if __name__ == '__main__':
    app.run(debug=True)