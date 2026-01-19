"""Command-line interface for DHM Hydro QC pipeline processing."""

import click

from dhm_hydro_qc import __version__
from dhm_hydro_qc.pipeline import dhmhestesko_pipeline, dhmlinje_pipeline, execute_pipeline


@click.group()
@click.version_option(version=__version__)
def cli() -> None:
    """DHM Hydro QC - Process DHMTilpasning features with sea level changes.

    This tool provides batch processing capabilities for DHM linje and hestesko features,
    calculating consequences of sea level changes with integrated progress tracking.
    """
    pass


@cli.command()
@click.argument("dhmlinje-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("dtm-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("simsearise-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("output", type=click.Path(dir_okay=False))
@click.argument("output-flooded-areas", type=click.Path(dir_okay=False), required=False)
def dhmlinje(
    dhmlinje_file: str,
    dtm_file: str,
    simsearise_file: str,
    output: str,
    output_flooded_areas: str | None = None,
) -> None:
    """Process DHMLinje features.

    Processes DHMLinje vector features by sampling terrain and sea level data,
    calculating consequences, and generating output files for both processed
    features and optionally flooded area geometries.

    Output format is determined by file extension (.fgb, .gpkg, or .shp).

    \b
    Examples:
        dhm-hydro-qc dhmlinje input.fgb dtm.tif searise.tif output.fgb
        dhm-hydro-qc dhmlinje input.fgb dtm.tif searise.tif output.gpkg flooded_areas.gpkg
        dhm-hydro-qc dhmlinje input.fgb dtm.tif searise.tif output.shp flooded_areas.shp
    """
    click.echo(f"Processing DHM linje features from: {dhmlinje_file}")
    pipeline = dhmlinje_pipeline(dhmlinje_file, dtm_file, simsearise_file, output, output_flooded_areas)
    execute_pipeline(pipeline)
    click.echo(f"✓ Results written to: {output}")
    if output_flooded_areas:
        click.echo(f"✓ Flooded areas written to: {output_flooded_areas}")


@cli.command()
@click.argument("dhmhestesko-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("dtm-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("simsearise-file", type=click.Path(exists=True, dir_okay=False))
@click.argument("output", type=click.Path(dir_okay=False))
@click.argument("output-flooded-areas", type=click.Path(dir_okay=False), required=False)
@click.option(
    "--max-profile-sample-dist",
    type=float,
    default=0.2,
    show_default=True,
    help="Maximum distance between samples along the horseshoe profile.",
)
def dhmhestesko(
    dhmhestesko_file: str,
    dtm_file: str,
    simsearise_file: str,
    output: str,
    max_profile_sample_dist: float,
    output_flooded_areas: str | None = None,
) -> None:
    """Process DHMHestesko (horseshoe) features.

    Processes DHMHestesko vector features by exploding horseshoe geometries,
    sampling terrain and sea level data, calculating consequences, and generating
    output files for both processed features and optionally flooded area geometries.

    Output format is determined by file extension (.fgb, .gpkg, or .shp).

    \b
    Examples:
        dhm-hydro-qc dhmhestesko input.fgb dtm.tif searise.tif output.fgb
        dhm-hydro-qc dhmhestesko input.fgb dtm.tif searise.tif output.gpkg flooded_areas.gpkg
        dhm-hydro-qc dhmhestesko input.fgb dtm.tif searise.tif output.shp flooded_areas.shp \\
            --max-profile-sample-dist 1.0
    """
    click.echo(f"Processing DHM hestesko features from: {dhmhestesko_file}")
    click.echo(f"Max profile sample distance: {max_profile_sample_dist}")
    pipeline = dhmhestesko_pipeline(
        dhmhestesko_file,
        dtm_file,
        simsearise_file,
        max_profile_sample_dist,
        output,
        output_flooded_areas,
    )
    execute_pipeline(pipeline)
    click.echo(f"✓ Results written to: {output}")
    if output_flooded_areas:
        click.echo(f"✓ Flooded areas written to: {output_flooded_areas}")


if __name__ == "__main__":
    cli()
