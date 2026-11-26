import pandas as pd
import pydeck as pdk


def get_station_color(row):
    """Assign a map color based on rental availability."""
    if (
        pd.isna(row["is_installed"])
        or pd.isna(row["is_renting"])
        or pd.isna(row["bikes_available"])
        or row["is_installed"] != 1
        or row["is_renting"] != 1
    ):
        return [128, 128, 128, 180]

    if row["bikes_available"] == 0:
        return [220, 38, 38, 200]

    if row["bikes_available"] < 5:
        return [245, 158, 11, 200]

    return [22, 163, 74, 200]


def create_live_map(df: pd.DataFrame) -> pdk.Deck:
    """Create an interactive station availability map."""
    map_df = df.dropna(subset=["latitude", "longitude"]).copy()

    map_df["color"] = map_df.apply(get_station_color, axis=1)

    layer = pdk.Layer(
        "ScatterplotLayer",
        data=map_df,
        get_position="[longitude, latitude]",
        get_fill_color="color",
        get_radius=60,
        radius_min_pixels=8 if len(map_df) <= 10 else 3,
        radius_max_pixels=18 if len(map_df) <= 10 else 12,
        pickable=True,
        auto_highlight=True,
    )

    if len(map_df) == 1:
        latitude = float(map_df["latitude"].iloc[0])
        longitude = float(map_df["longitude"].iloc[0])
        zoom = 15
    elif 1 < len(map_df) <= 10:
        latitude = float(map_df["latitude"].mean())
        longitude = float(map_df["longitude"].mean())
        zoom = 12
    else:
        latitude = 48.8566
        longitude = 2.3522
        zoom = 11

    view_state = pdk.ViewState(
        latitude=latitude,
        longitude=longitude,
        zoom=zoom,
        pitch=0,
    )
    

    tooltip = {
        "text": (
            "{station_name}\n"
            "Available bikes: {bikes_available}\n"
            "Mechanical bikes: {mechanical_bikes}\n"
            "Electric bikes: {electric_bikes}\n"
            "Available docks: {docks_available}\n"
            "Capacity: {capacity}\n"
            "Collection age: {pipeline_age_minutes} min\n"
            "Source-reported age: {source_age_minutes} min"
        )
    }

    return pdk.Deck(
        layers=[layer],
        initial_view_state=view_state,
        tooltip=tooltip,
        map_style="light",
    )
