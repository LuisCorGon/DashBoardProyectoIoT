from dash import Dash, html
import dash_bootstrap_components as dbc

app = Dash(__name__, external_stylesheets=[dbc.themes.BOOTSTRAP])

app.layout = dbc.Container(
    [
        dbc.Row(
            [
                dbc.Col(html.Div([html.P("Contenido")], style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh'}), width=6),
                dbc.Col(html.Div([html.P("Contenido")], style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh'}), width=6),
            ],
            className="mb-4",
        ),
        dbc.Row(
            [
                dbc.Col(html.Div([html.P("Contenido")], style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh'}), width=6),
                dbc.Col(html.Div([html.P("contenido")], style={'backgroundColor': 'rgba(211, 211, 211, 0.5)', 'height': '50vh'}), width=6),
            ],
        ),
    ],
    fluid=True,
    style={'height': '100vh'}
)

if __name__ == '__main__':
    app.run(debug=True)