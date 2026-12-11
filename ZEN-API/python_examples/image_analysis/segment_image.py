# ruff: noqa: E402 -- imports follow the direct-script path bootstrap.
# Allow running this file directly from an IDE or any working directory.
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from matplotlib import pyplot as plt
from pylibCZIrw import czi as pyczi
from zen_api_utils.misc import set_logging

from python_examples.shared.paths import DATA_DIR, OUTPUT_DIR, require_file
from python_examples.shared.processing_tools import segment_czi

logger = set_logging()

filepath_overview = str(DATA_DIR / "OverViewScan.czi")
open_czi = True

OUTPUT_FOLDER = OUTPUT_DIR / "segment_image"


def main() -> None:
    require_file(filepath_overview)
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=False)
    logger.info(f"Segment File: {filepath_overview}")

    savename_seg, results, csvfile, objects = segment_czi(
        filepath_overview,
        savepath=str(OUTPUT_FOLDER),
        chindex=0,
        filter_method="gaussian",
        filter_size=7,
        min_objectsize=100000,
        max_holesize=1000,
        add_polygons=True,
    )

    if open_czi:
        with pyczi.open_czi(str(savename_seg)) as czidoc:
            # read a 2d image plane
            img2d = czidoc.read(plane={"C": 0})

        # show the 2D image plane
        fig1, ax = plt.subplots(1, 1, figsize=(12, 8))
        ax.imshow(
            img2d[..., 0],
            cmap=plt.get_cmap("inferno"),
            vmin=img2d.min(),
            vmax=img2d.max(),
        )

        for tr_id in range(results.shape[0]):
            # get list with X and Y positions for polygon
            xpos = results["polygon"][tr_id][1]
            ypos = results["polygon"][tr_id][0]

            ax.plot(xpos, ypos, "w--", lw=2, alpha=1.0)

        ax.set_title(savename_seg)
        plt.show()


if __name__ == "__main__":
    main()
