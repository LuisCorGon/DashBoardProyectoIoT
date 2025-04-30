import dash
from dash import dcc, html
from dash.dependencies import Input, Output
import dash_bootstrap_components as dbc

# Inicializar la app con un tema de Bootstrap
app = dash.Dash(__name__, external_stylesheets=[dbc.themes.DARKLY])

# Barra lateral con opciones
sidebar = dbc.Container([
    html.H3("Dashboard", className="text-white mt-4 text-start h5"),
    html.Hr(),
    dbc.Nav(
        [
            dbc.NavLink("Opción 1", href="/opcion1", active="exact"),
            dbc.NavLink("Opción 2", href="/opcion2", active="exact"),
        ],
        vertical=True,
        pills=True,
        className="mt-3"
    ),
], style={"position": "fixed", "top": 0, "left": 0, "height": "100vh", "width": "200px", "background": "#222", "padding": "20px"})

# Contenido dinámico
content = dbc.Container(id="page-content", className="mt-4", style={"margin-left": "220px", "padding": "20px"})

# Layout de la app
app.layout = html.Div([
    dcc.Location(id="url"),
    sidebar,
    html.Div(
        html.H1("Lead Acquisition", className="text-white"),
        style={"background": "#333", "padding": "15px", "color": "white", "margin-left": "200px"}
    ),
    content
], style={"overflow-x": "hidden"}) 

# Callback para cambiar contenido
@app.callback(
    Output("page-content", "children"),
    Input("url", "pathname")
)
def display_page(pathname):
    if pathname == "/opcion1":
        return html.Div([
            dbc.Row([
                dbc.Col(dbc.Card(body=True, style={"height": "100px"}), width=4, xs=12, sm=6, md=4, lg=3, xl=3),
                dbc.Col(dbc.Card(body=True, style={"height": "100px"}), width=4, xs=12, sm=6, md=4, lg=3, xl=3),
                dbc.Col(dbc.Card(body=True, style={"height": "100px"}), width=4, xs=12, sm=6, md=4, lg=3, xl=3),
            ])
        ])
    elif pathname == "/opcion2":
        return html.Div([
            dbc.Row([
                dbc.Col(dbc.Card(body=True, style={"height": "100px"}), width=4, xs=12, sm=6, md=4, lg=3, xl=3),
                dbc.Col(dbc.Card(body=True, style={"height": "100px"}), width=4, xs=12, sm=6, md=4, lg=3, xl=3),
                dbc.Col(dbc.Card(body=True, style={"height": "100px"}), width=4, xs=12, sm=6, md=4, lg=3, xl=3),
            ])
        ])
    return html.P("Selecciona una opción")

# Ejecutar la app
if __name__ == "__main__":
    app.run(debug=True)
