"""Processing functions for terrain, sea level, and consequence calculations."""

from collections.abc import Iterator
from typing import Any

import numpy as np
import rasterio

from dhm_hydro_qc.geometry import get_raster_aligned_bbox, get_raster_in_bbox, vectorize_raster
from dhm_hydro_qc.io import FeatureIterator


def resulting_z_setter(feature_source: FeatureIterator, attach_as: str = "resulting_z") -> FeatureIterator:
    """Set resulting Z values from sampled data."""

    def _generator() -> Iterator[dict[str, Any]]:
        for feature in feature_source:
            kotested = feature["properties"]["kotested"].lower()
            if kotested == "dhm":
                resulting_z = feature["dtm_values"].filled(0)  # fill nodata with 0
            elif kotested == "kote":
                # Use property 'kote' and make nparray of same length as number of coordinates
                kote = feature["properties"]["kote"]
                if kote is None:
                    raise ValueError(f"Feature has kotested='kote' but 'kote' property is None for feature {feature}.")
                resulting_z = np.full(len(feature["geometry"]["coordinates"]), kote)
            elif kotested == "objekt":
                # Extract Z values from geometry coordinates
                resulting_z = np.array([coord[2] for coord in feature["geometry"]["coordinates"]])
            else:  # error
                raise ValueError(f"Unknown kotested value: {kotested}")

            feature[attach_as] = resulting_z
            yield feature

    # Schema doesn't change - just pass through
    return FeatureIterator(_generator(), feature_source.schema)


def ny_havkote_beregner(feature_source: FeatureIterator) -> FeatureIterator:
    """Calculate sea level (havkote) values for features."""

    def _generator() -> Iterator[dict[str, Any]]:
        for feature in feature_source:
            resulting_z = feature["resulting_z"]
            searise_values = feature["searise_values"].filled(0)  # sim-searise har nodata i havet. Sæt til kote 0.
            terraen_0 = resulting_z[0]
            terraen_1 = resulting_z[-1]
            havkote_0 = searise_values[0]
            havkote_1 = searise_values[-1]
            ny_havkote_0 = min(havkote_0, max(terraen_0, terraen_1, havkote_1))
            ny_havkote_1 = min(havkote_1, max(terraen_0, terraen_1, havkote_0))
            delta_havkote_0 = havkote_0 - ny_havkote_0
            delta_havkote_1 = havkote_1 - ny_havkote_1
            max_delta_havkote = max(delta_havkote_0, delta_havkote_1)

            # Tilføj konsekvens oplysninger til feature
            decimals = 2  # Round to 2 decimals
            feature["properties"]["terraen_0"] = round(float(terraen_0), decimals)
            feature["properties"]["terraen_1"] = round(float(terraen_1), decimals)
            feature["properties"]["havkote_0"] = round(float(havkote_0), decimals)
            feature["properties"]["havkote_1"] = round(float(havkote_1), decimals)
            feature["properties"]["ny_havkote_0"] = round(float(ny_havkote_0), decimals)
            feature["properties"]["ny_havkote_1"] = round(float(ny_havkote_1), decimals)
            feature["properties"]["delta_havkote_0"] = round(float(delta_havkote_0), decimals)
            feature["properties"]["delta_havkote_1"] = round(float(delta_havkote_1), decimals)
            feature["properties"]["max_delta_havkote"] = round(float(max_delta_havkote), decimals)
            yield feature

    # Update schema with new fields
    updated_schema = feature_source.schema.copy()
    kote_type = "float:6.2"
    updated_schema["properties"].update(
        {
            "terraen_0": kote_type,
            "terraen_1": kote_type,
            "havkote_0": kote_type,
            "havkote_1": kote_type,
            "ny_havkote_0": kote_type,
            "ny_havkote_1": kote_type,
            "delta_havkote_0": kote_type,
            "delta_havkote_1": kote_type,
            "max_delta_havkote": kote_type,
        }
    )
    return FeatureIterator(_generator(), updated_schema)


def konsekvens_beregner(
    feature_source: FeatureIterator, dtm_raster: str, searise_raster: str, vectorize_flooded_areas: bool = False
) -> FeatureIterator:
    """Estimate area and volume consequences for features."""

    def _generator() -> Iterator[dict[str, Any]]:
        bbox_size = 2000  # side length of bbox around line to sample raster
        with (
            rasterio.open(dtm_raster) as dtm_src,
            rasterio.open(searise_raster) as searise_src,
        ):
            for f in feature_source:
                # only calculate if max_delta_havkote > 0
                if f["properties"]["max_delta_havkote"] <= 0:
                    f["properties"]["affected_area_m2"] = 0.0
                    f["properties"]["affected_volume_m3"] = 0.0
                    f["flooded_area_geom"] = None
                    yield f
                    continue
                # Array ix for den ende, som har den højeste havkote ændring
                ix = 0 if f["properties"]["delta_havkote_0"] >= f["properties"]["delta_havkote_1"] else -1
                # Coordinate for den ende
                coord = f["geometry"]["coordinates"][ix]
                # Eksisterende Havkote for den side, hvor der sker en ændring
                existing_havkote = f["searise_values"][ix]
                # Nye havkote for den side, hvor der sker en ændring
                new_havkote = f["properties"]["ny_havkote_0"] if ix == 0 else f["properties"]["ny_havkote_1"]
                # Hent eksisterende havkoter i "et område omkring" linjen
                aligned_bbox = get_raster_aligned_bbox(searise_src, coord, bbox_size)
                searise_array, searise_array_transform = get_raster_in_bbox(searise_src, aligned_bbox)
                # Hvor mange celler har havkote == existing_havkote
                # (vi antager, at alle områder med samme havkote som linjens havkote bliver påvirket)
                affected_cells = searise_array == existing_havkote
                # Areal pr celle
                cell_area = abs(searise_src.transform.a * searise_src.transform.e)  # pixel width * pixel height
                affected_area_m2 = np.sum(affected_cells) * cell_area
                # Hent eksisterende terrænkoter i samme område
                dtm_array, dtm_array_transform = get_raster_in_bbox(dtm_src, aligned_bbox)
                # Kontroller at transforms matcher og dermed giver mening at sammenligne arrays 1:1
                if not searise_array_transform.almost_equals(dtm_array_transform):
                    raise ValueError(
                        f"Transforms for searise and dtm do not match "
                        f"{searise_array_transform} vs {dtm_array_transform}"
                    )
                # Beregn volumen som sum af (gammel havkote - max(terrænkote, new_havkote)) for alle påvirkede celler
                affected_volume_m3 = np.sum(
                    (searise_array - np.maximum(dtm_array, new_havkote))[affected_cells] * cell_area
                )

                # Tilføj konsekvens oplysninger til feature
                f["properties"]["affected_area_m2"] = round(float(affected_area_m2), 2)
                f["properties"]["affected_volume_m3"] = round(float(affected_volume_m3), 2)

                if vectorize_flooded_areas:
                    # Vektoriser affected area
                    flooded_area_geom = vectorize_raster(affected_cells, searise_array_transform)
                    # Rasteriser og tilføj til feature
                    f["flooded_area_geom"] = flooded_area_geom

                yield f

    # Update schema with new fields
    updated_schema = feature_source.schema.copy()
    updated_schema["properties"].update(
        {
            "affected_area_m2": "float:10.2",
            "affected_volume_m3": "float:12.2",
        }
    )
    return FeatureIterator(_generator(), updated_schema)
