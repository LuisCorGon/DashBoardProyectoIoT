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

# MQTT Topics
MQTT_TOPIC_SENSOR = "zigbee2mqtt/sensor"
MQTT_TOPIC_TEMP_HUM = "zigbee2mqtt/sensor_amb"
MQTT_TOPIC_SIREN = "zigbee2mqtt/alarma"
MQTT_TOPIC_MOTION_1 = "zigbee2mqtt/minisensor_1"
MQTT_TOPIC_MOTION_2 = "zigbee2mqtt/minisensor_2"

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

# MQTT Callbacks
def on_message(client, userdata, msg):
    global door_state, siren_state, motion_state_1, motion_state_2, temp_array, hum_array
    topic = msg.topic
    payload = json.loads(msg.payload.decode())

    if topic == MQTT_TOPIC_SENSOR and "contact" in payload:
        door_state = "Closed" if payload["contact"] else "Open"

    elif topic == MQTT_TOPIC_MOTION_1 and "occupancy" in payload:
        motion_state_1 = "Active" if payload["occupancy"] else "Inactive"

    elif topic == MQTT_TOPIC_MOTION_2 and "occupancy" in payload:
        motion_state_2 = "Active" if payload["occupancy"] else "Inactive"

    elif topic == MQTT_TOPIC_SIREN and "alarma" in payload:
        siren_state = "ON" if payload["alarma"] else "OFF"

    elif topic == MQTT_TOPIC_TEMP_HUM and "temperature" in payload and "humidity" in payload:
        temperature = payload.get("temperature", "N/A")
        humidity = payload.get("humidity", "N/A")
        temp_array.append(temperature)
        hum_array.append(humidity)

# Subscribe to all topics
def on_connect(client, userdata, flags, rc):
    print("[MQTT] Connected.")
    client.subscribe(MQTT_TOPIC_SENSOR)
    client.subscribe(MQTT_TOPIC_TEMP_HUM)
    client.subscribe(MQTT_TOPIC_SIREN)
    client.subscribe(MQTT_TOPIC_MOTION_1)
    client.subscribe(MQTT_TOPIC_MOTION_2)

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
def create_main_layout(theme='light'):
    is_dark = theme == 'dark'
    bg_color = '#1e1e1e' if is_dark else '#f8f9fa'
    text_color = '#ffffff' if is_dark else '#000000'
    card_color = '#2c2c2c' if is_dark else '#ddd'
    card_left_color = '#5d5d5d' if is_dark else '#ffffff'

    fontFamily_tittles = "Trebuchet MS, sans-serif"

    return dbc.Container([
        dbc.Row([
            dbc.Col(html.H2("Dashboard de Monitoreo 📊", className="my-3",
                            style={"color": text_color, "fontFamily": fontFamily_tittles}), width=10),
            dbc.Col(
                html.Div([
                    dbc.Checklist(
                        options=[{"label": "", "value": "dark"}],
                        value=['dark'] if is_dark else [],
                        id="theme-switch",
                        switch=True,
                        style={"display": "inline-block",
                               "marginRight": "10px",
                               "marginTop": "6px",
                               "verticalAlign": "middle"
                               }
                    ),
                    html.Span("🌙" if is_dark else "🌞", id="theme-icon",
                              style={"fontSize": "1.5rem", "verticalAlign": "middle", "color": text_color})
                ], style={"textAlign": "right", "paddingTop": "0.5rem"}),
                width=2
            ),
        ]),
        dbc.Row([
            dbc.Col(
                dbc.Nav([
                    dbc.CardBody(
                        dbc.NavItem(dcc.Link("🚨  Control Mov/Alarm ", href="/sub1", className="nav-link",
                                             style={"color": text_color, "fontFamily": fontFamily_tittles,
                                                    "textAlign": "center"})),
                        style={'backgroundColor': card_left_color, 'borderRadius': '15px',
                               'boxShadow': '0px 4px 10px rgba(0,0,0,0.2)', 'marginTop': '15px'}),
                    dbc.CardBody(
                        dbc.NavItem(dcc.Link("🌡️   Control Temp/Hum", href="/sub2", className="nav-link",
                                             style={"color": text_color, "fontFamily": fontFamily_tittles,
                                                    "textAlign": "center"})),
                        style={'backgroundColor': card_left_color, 'borderRadius': '15px',
                               'boxShadow': '0px 4px 10px rgba(0,0,0,0.2)', 'marginTop': '15px'}),
                ], vertical=True, pills=True),
                width=2, style={'backgroundColor': card_color, 'height': '81vh', 'borderRadius': "15px"}),
            dbc.Col([
                html.Div(id='main-content-1',
                         style={'backgroundColor': card_color, 'height': '40vh', 'marginBottom': '10px',
                                'borderRadius': '15px'}),
                html.Div(id='main-content-2',
                         style={'backgroundColor': card_color, 'height': '40vh', 'marginBottom': '10px',
                                'borderRadius': '15px'})
            ], width=10)
        ]),
        dcc.Interval(id='interval-component', interval=1000, n_intervals=0)
    ], fluid=True, style={'height': '100vh', 'backgroundColor': bg_color})


app.layout = html.Div([
    dcc.Location(id='url', refresh=False),
    dcc.Store(id='theme-store', storage_type='session'),
    html.Div(id='page-content')
])


# Call back to update theme icon
@app.callback(
    Output("theme-icon", "children"),
    [Input("theme-switch", "value")]
)
def update_theme_icon(value):
    return "🌙" if 'dark' in value else "🌞"


# Callback to update the theme
@app.callback(
    Output('theme-store', 'data'),
    [Input('theme-switch', 'value')]
)
def update_theme(value):
    return 'dark' if 'dark' in value else 'light'


# Callback to update the layout
@app.callback(
    Output('page-content', 'children'),
    [Input('theme-store', 'data')]
)
def update_layout(theme):
    return create_main_layout(theme)


# Callback to update the main content
@app.callback(
    [Output('main-content-1', 'children'), Output('main-content-2', 'children')],
    [Input('url', 'pathname'), Input('interval-component', 'n_intervals')]
)
def update_main_content(pathname, theme):
    text_color = '#ffffff' if theme == 'dark' else '#000000'
    bg_graph_color = '#2c2c2c' if theme == 'dark' else '#ddd'

    if pathname == '/sub2':
        return (
            dcc.Graph(
                id='temperature-graph',
                config={'displayModeBar': False},
                style={'height': '100%'},
                animate=True,
                figure={
                    "data": [
                        {"x": list(range(len(temp_array))), "y": temp_array, "type": "scatter", "mode": "lines", "name": "Temperature"}
                    ],
                    "layout": {
                        "title": {"text": "Temperature Over Time", "font": {"color": text_color}},
                        "xaxis": {"title": "Time", "color": text_color},
                        "yaxis": {"title": "Temperature (°C)", "color": text_color},
                        "plot_bgcolor": bg_graph_color,
                        "paper_bgcolor": bg_graph_color,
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
                        {"x": list(range(len(hum_array))), "y": hum_array, "type": "scatter", "mode": "lines", "name": "Humidity"}
                    ],
                    "layout": {
                        "title": {"text": "Humidity Over Time", "font": {"color": text_color}},
                        "xaxis": {"title": "Time", "color": text_color},
                        "yaxis": {"title": "Humidity (%)", "color": text_color},
                        "plot_bgcolor": bg_graph_color,
                        "paper_bgcolor": bg_graph_color,
                    }
                }
            ),

        )
    elif pathname in ['/sub1', '/']:
        return (
            html.Div([
                dbc.Row([
                    dbc.Col(html.Div(f"Puerta / Ventana: {door_state}",
                                     style={'color': text_color, 'marginTop': '10px', 'marginLeft': '20px'}), width=3),
                    dbc.Col(html.Div(f"Sensor de Movimiento 1: {motion_state_1}",
                                     style={'color': text_color, 'marginTop': '10px'}), width=3),
                    dbc.Col(html.Div(f"Sensor de Movimiento 2: {motion_state_2}",
                                     style={'color': text_color, 'marginTop': '10px'}), width=3),
                    dbc.Col(html.Div(f"Sirena / Alarma: {siren_state}",
                                     style={'color': text_color, 'marginTop': '10px'}), width=3),
                ]),
                html.Div([
                    html.Button('Arrancar la Sirena', id='start-siren-button', n_clicks=0),
                    html.Button('Parar Sirena', id='stop-siren-button', n_clicks=0, style={'marginTop': '10px'})
                ], style={'marginTop': '10px'})
            ]),
            html.Div([
                dbc.Row()  # Placeholder for additional content
            ])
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
                "y": [[temp_array[-1]]]  # Append the new y value
            },
            {
                "x": [[len(hum_array) - 1]],  # Append the new x value
                "y": [[hum_array[-1]]]  # Append the new y value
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