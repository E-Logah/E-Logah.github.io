"""Dash user interface for the Grazioso Salvare rescue-animal dashboard.

Run from the project folder with:  python -m grazioso.dashboard
(set AAC_USER and AAC_PASSWORD first; see README.md).
"""

from __future__ import annotations

import base64
import logging
import os
from typing import Any, Dict, List, Optional

import dash_leaflet as dl
import pandas as pd
import plotly.express as px
from dash import Dash, dash_table, dcc, html
from dash.dependencies import Input, Output

from .animal_data import breed_counts, query_animals, table_columns
from .animal_shelter import AnimalShelter, ShelterError
from .config import Settings
from .rescue_rules import RESCUE_TYPES

logger = logging.getLogger(__name__)

TITLE = "Grazioso Salvare Dashboard - Ernest Kofi Logah"

FILTER_OPTIONS = [
    {"label": " Water Rescue", "value": "water"},
    {"label": " Mountain or Wilderness Rescue", "value": "mountain"},
    {"label": " Disaster or Individual Tracking", "value": "disaster"},
    {"label": " Reset (show all)", "value": "reset"},
]


def find_logo(directory: str = ".") -> Optional[str]:
    """Return the logo as a data URI, or None when no logo file is present."""
    try:
        names = os.listdir(directory)
    except OSError:
        return None

    logo_file = next(
        (n for n in names if "logo" in n.lower() and n.lower().endswith((".png", ".jpg", ".jpeg"))),
        None,
    )
    if logo_file is None:
        return None

    with open(os.path.join(directory, logo_file), "rb") as image:
        encoded = base64.b64encode(image.read()).decode()
    mime = "png" if logo_file.lower().endswith(".png") else "jpeg"
    return f"data:image/{mime};base64,{encoded}"


def build_layout(logo_src: Optional[str]) -> html.Div:
    """Build the page layout (the View). Data is filled in by the callbacks."""
    return html.Div(
        [
            html.Center(
                [
                    html.A(
                        html.Img(src=logo_src, style={"height": "120px"}),
                        href="https://www.snhu.edu",
                        target="_blank",
                    )
                    if logo_src
                    else html.Div(),
                    html.B(html.H1(TITLE)),
                ]
            ),
            html.Hr(),
            html.Div(
                [
                    html.B("Filter by rescue type: "),
                    dcc.RadioItems(
                        id="filter-type",
                        options=FILTER_OPTIONS,
                        value="reset",
                        inline=True,
                        labelStyle={"marginRight": "20px"},
                    ),
                ],
                style={"padding": "10px"},
            ),
            html.Div(id="status-message", style={"color": "#B3261E", "padding": "0 10px"}),
            html.Hr(),
            dash_table.DataTable(
                id="datatable-id",
                columns=[],
                data=[],
                page_size=10,
                page_action="native",
                sort_action="native",
                sort_mode="multi",
                filter_action="native",
                row_selectable="single",
                selected_rows=[0],
                column_selectable="single",
                style_table={"overflowX": "auto"},
                style_cell={
                    "textAlign": "left",
                    "minWidth": "100px",
                    "maxWidth": "220px",
                    "whiteSpace": "normal",
                },
                style_header={"fontWeight": "bold"},
            ),
            html.Br(),
            html.Hr(),
            html.Div(
                className="row",
                style={"display": "flex", "flexWrap": "wrap"},
                children=[
                    html.Div(id="graph-id", style={"flex": "1", "minWidth": "450px"}),
                    html.Div(id="map-id", style={"flex": "1", "minWidth": "450px"}),
                ],
            ),
        ]
    )


def register_callbacks(app: Dash, shelter: AnimalShelter) -> None:
    """Connect the controls to the data (the Controller)."""

    @app.callback(
        [
            Output("datatable-id", "data"),
            Output("datatable-id", "columns"),
            Output("datatable-id", "selected_rows"),
            Output("status-message", "children"),
        ],
        [Input("filter-type", "value")],
    )
    def update_dashboard(filter_type: str):
        """Run the query for the chosen rescue type and fill the table."""
        try:
            frame = query_animals(shelter, filter_type)
        except ShelterError:
            # A database failure is reported to the user and is not shown as "no results".
            return [], [], [], "The database could not be reached. Please try again later."
        except ValueError:
            logger.exception("Unexpected rescue type %r", filter_type)
            return [], [], [], "That filter is not available."
        return frame.to_dict("records"), table_columns(frame), [0], ""

    @app.callback(
        Output("datatable-id", "style_data_conditional"),
        [Input("datatable-id", "selected_columns")],
    )
    def update_styles(selected_columns: Optional[List[str]]):
        """Highlight the selected column."""
        if not selected_columns:
            return []
        return [
            {"if": {"column_id": column}, "background_color": "#D2F3FF"}
            for column in selected_columns
        ]

    @app.callback(
        Output("graph-id", "children"),
        [Input("datatable-id", "derived_virtual_data")],
    )
    def update_graphs(view_data: Optional[List[Dict[str, Any]]]):
        """Show a pie chart of breeds in the rows currently displayed."""
        if not view_data:
            return [html.P("No animals match this filter.")]
        counts = breed_counts(pd.DataFrame.from_dict(view_data))
        if counts.empty:
            return [html.P("No breed information is available.")]
        chart = px.pie(names=counts.index, values=counts.values, title="Breeds in Current View")
        return [dcc.Graph(figure=chart)]

    @app.callback(
        Output("map-id", "children"),
        [
            Input("datatable-id", "derived_virtual_data"),
            Input("datatable-id", "derived_virtual_selected_rows"),
        ],
    )
    def update_map(view_data, selected_rows):
        """Show the selected animal on a map."""
        if not view_data:
            return []
        frame = pd.DataFrame.from_dict(view_data)
        if not {"location_lat", "location_long"}.issubset(frame.columns):
            return [html.P("No location information is available.")]

        # Only single-row selection is allowed, so the list holds at most one index.
        row = selected_rows[0] if selected_rows and selected_rows[0] < len(frame) else 0
        lat = frame.iloc[row]["location_lat"]
        lon = frame.iloc[row]["location_long"]
        return [
            dl.Map(
                style={"width": "100%", "height": "500px"},
                center=[lat, lon],
                zoom=11,
                children=[
                    dl.TileLayer(id="base-layer-id"),
                    dl.Marker(
                        position=[lat, lon],
                        children=[
                            dl.Tooltip(frame.iloc[row]["breed"]),
                            dl.Popup([html.H1("Animal Name"), html.P(frame.iloc[row]["name"])]),
                        ],
                    ),
                ],
            )
        ]


def create_app(shelter: AnimalShelter) -> Dash:
    """Build the Dash application around an AnimalShelter."""
    app = Dash("GraziosoSalvare")
    app.layout = build_layout(find_logo())
    register_callbacks(app, shelter)
    return app


def main() -> None:
    """Read settings from the environment and start the dashboard."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = Settings.from_env()
    with AnimalShelter(settings) as shelter:
        app = create_app(shelter)
        logger.info("Starting dashboard on %s:%s", settings.dash_host, settings.dash_port)
        app.run(host=settings.dash_host, port=settings.dash_port, debug=settings.dash_debug)


if __name__ == "__main__":
    main()
