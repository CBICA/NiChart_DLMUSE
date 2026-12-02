import argparse
import os
import shutil
import subprocess
import tempfile
import sys
from pathlib import Path
import pandas as pd


# This wrapper script just adapts NiChart_DLMUSE to take two separate output args. Everything else is passed transparently

# Files written to the top level of the app's output directory that belong in the
# CSV output rather than alongside the segmentations. DLMUSE_QC.csv is produced
# whenever QC is enabled, which it is by default as of NiChart_DLMUSE 1.1.0.
# Matched by exact name, so the per-subject {MRID}_DLMUSE_Volumes.csv files are
# deliberately not matched: they stay with the segmentations, as they always have.
CSV_OUTPUTS = ("DLMUSE_Volumes.csv", "DLMUSE_QC.csv")


def main():
    parser = argparse.ArgumentParser(description="Wrapper", allow_abbrev=False)
    parser.add_argument("-i", "--in_dir", required=True, help="Input directory")
    parser.add_argument(
        "-o1",
        "--out_segs",
        required=True,
        help="Output directory for segmentation files",
    )
    parser.add_argument(
        "-o2", "--out_csvs", required=True, help="Output directory for CSV files"
    )

    # Parse known args; leave the rest for original app
    args, extra_args = parser.parse_known_args()

    input_dir = args.in_dir
    seg_dir = Path(args.out_segs)
    csv_dir = Path(args.out_csvs)

    seg_dir.mkdir(parents=True, exist_ok=True)
    csv_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp_output:
        tmp_output_path = Path(tmp_output)
        print(f"Input dir: {input_dir}, Seg dir: {seg_dir}, CSV dir: {csv_dir}, tmp dir: {tmp_output_path}")
        # Build command to run original application

        cmd = [
            "NiChart_DLMUSE",
            "-i",
            input_dir,
            "-o",
            str(tmp_output_path),
        ] + extra_args

        print("Running:", " ".join(cmd), flush=True)
        # subprocess.run, not os.system: no shell means no quoting surprises in
        # passed-through arguments, and the return code is actually available.
        returncode = subprocess.run(cmd).returncode
        if returncode != 0:
            # Fail without copying anything out. A partially populated output
            # directory would otherwise look like a completed step to the API's
            # output checks.
            print(f"NiChart_DLMUSE exited {returncode}; no outputs copied.", file=sys.stderr)
            sys.exit(returncode)

        # Copy output files
        for item in tmp_output_path.rglob("*"):
            if item.is_file():
                if item.name in CSV_OUTPUTS:
                    shutil.copy2(item, csv_dir / item.name)
                else:
                    dest_path = seg_dir / item.relative_to(tmp_output_path)
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    print(f"Destination path for segmentation-side file: {dest_path}")
                    shutil.copy2(item, dest_path)

    # Post-process DLMUSE_Volumes.csv
    csv_path = csv_dir / "DLMUSE_Volumes.csv"
    if csv_path.exists():
        df = pd.read_csv(csv_path)
        new_columns = []
        for col in df.columns:
            try:
                num = int(col)
                new_columns.append(f"DL_MUSE_Volume_{num}")
            except ValueError:
                new_columns.append(col)  # keep non-integer columns like 'MRID' unchanged
        df.columns = new_columns
        df.to_csv(csv_path, index=False)
    else:
        print("Warning: DLMUSE_Volumes.csv not found in output CSV directory.")

    # Delete temporary output files
    if os.path.exists(os.path.join(seg_dir / "temp_working_dir")):
        shutil.rmtree(os.path.join(seg_dir / "temp_working_dir"))


if __name__ == "__main__":
    main()

