"""Command-line interface for DHM Hydro QC pipeline processing."""

import click

from dhm_hydro_qc import __version__
from dhm_hydro_qc.pipeline import dhmhestesko_pipeline, dhmlinje_pipeline, execute_pipeline


@click.group()
@click.version_option(version=__version__)
def cli() -> None:
    """DHM Hydro QC - Process hydro features with sea level changes.

    This tool provides batch processing capabilities for DHM linje and hestesko features,
    calculating consequences of sea level changes with integrated progress tracking.
    """
    pass


@cli.command()
@click.argument("dhmlinje-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("dtm-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("simsearise-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("output-consequence-file", type=click.Path(dir_okay=False))
@click.argument("output-area-file", type=click.Path(dir_okay=False))
def dhmlinje(
    dhmlinje_file: str,
    dtm_file: str,
    simsearise_file: str,
    output_consequence_file: str,
    output_area_file: str,
) -> None:
    """Process DHM linje features.

    Processes DHM linje vector features by sampling terrain and sea level data,
    calculating consequences, and generating output files for both consequence
    results and flooded area geometries.

    \b
    Example:
        dhm-qc dhmlinje input.fgb dtm.tif searise.tif output_conseq.fgb output_area.fgb
    """
    click.echo(f"Processing DHM linje features from: {dhmlinje_file}")
    pipeline = dhmlinje_pipeline(dhmlinje_file, dtm_file, simsearise_file, output_consequence_file, output_area_file)
    execute_pipeline(pipeline)
    click.echo(f"✓ Consequence results written to: {output_consequence_file}")
    click.echo(f"✓ Flooded areas written to: {output_area_file}")


@cli.command()
@click.argument("dhmhestesko-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("dtm-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("simsearise-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("output-consequence-file", type=click.Path(dir_okay=False))
@click.argument("output-area-file", type=click.Path(dir_okay=False))
@click.option(
    "--max-profile-sample-dist",
    type=float,
    default=1.0,
    show_default=True,
    help="Maximum distance between samples along the horseshoe profile.",
)
def dhmhestesko(
    dhmhestesko_file: str,
    dtm_file: str,
    simsearise_file: str,
    output_consequence_file: str,
    output_area_file: str,
    max_profile_sample_dist: float,
) -> None:
    """Process DHM hestesko (horseshoe) features.

    Processes DHM hestesko vector features by exploding horseshoe geometries,
    sampling terrain and sea level data, calculating consequences, and generating
    output files for both consequence results and flooded area geometries.

    \b
    Example:
        dhm-qc dhmhestesko input.fgb dtm.tif searise.tif output_conseq.fgb output_area.fgb
        dhm-qc dhmhestesko input.fgb dtm.tif searise.tif output.fgb areas.fgb --max-profile-sample-dist 2.0
    """
    click.echo(f"Processing DHM hestesko features from: {dhmhestesko_file}")
    click.echo(f"Max profile sample distance: {max_profile_sample_dist}")
    pipeline = dhmhestesko_pipeline(
        dhmhestesko_file,
        dtm_file,
        simsearise_file,
        max_profile_sample_dist,
        output_consequence_file,
        output_area_file,
    )
    execute_pipeline(pipeline)
    click.echo(f"✓ Consequence results written to: {output_consequence_file}")
    click.echo(f"✓ Flooded areas written to: {output_area_file}")


if __name__ == "__main__":
    cli()
