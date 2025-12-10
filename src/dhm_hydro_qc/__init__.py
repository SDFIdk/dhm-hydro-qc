"""DHM Hydro Quality Control tools."""

__version__ = "0.1.0"

from dhm_hydro_qc.pipeline import dhmlinje_pipeline


def process_dhmlinje(
    dhmlinje_file: str, dtm_file: str, simsearise_file: str, output_consequence_file: str, output_area_file: str
) -> None:
    """Process DHM linje file to calculate consequences and write outputs."""
    pipeline = dhmlinje_pipeline(
        dhmlinje_file,
        dtm_file,
        simsearise_file,
        output_consequence_file,
        output_area_file,
    )
    for _ in pipeline:
        pass
