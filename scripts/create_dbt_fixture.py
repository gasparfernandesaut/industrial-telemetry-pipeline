"""Create a tiny Parquet input for dbt integration tests."""

from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

DEFAULT_OUTPUT = Path("data/processed/dbt_fixture.parquet")


def create_fixture(output_path: Path) -> None:
    """Write deterministic readings with two dates and a known sampling gap."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    Path("data/analytics").mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(database=":memory:")
    try:
        connection.execute(
            """
            COPY (
                SELECT *
                FROM (
                    VALUES
                        (
                            0, TIMESTAMP '2020-02-01 00:00:00',
                            1.0, 8.0, 7.9, 0.0, 8.0, 50.0, 4.0,
                            0, 1, 0, 1, 0, 1, 1, 0
                        ),
                        (
                            10, TIMESTAMP '2020-02-01 00:00:10',
                            3.0, 10.0, 9.9, 0.0, 10.0, 54.0, 6.0,
                            1, 0, 1, 1, 0, 1, 1, 0
                        ),
                        (
                            20, TIMESTAMP '2020-02-02 00:00:10',
                            5.0, 7.0, 6.9, 0.0, 6.0, 60.0, 2.0,
                            1, 1, 0, 1, 0, 1, 1, 0
                        )
                ) AS readings(
                    source_index,
                    timestamp,
                    TP2,
                    TP3,
                    H1,
                    DV_pressure,
                    Reservoirs,
                    Oil_temperature,
                    Motor_current,
                    COMP,
                    DV_eletric,
                    Towers,
                    MPG,
                    LPS,
                    Pressure_switch,
                    Oil_level,
                    Caudal_impulses
                )
            ) TO ? (FORMAT PARQUET)
            """,
            [str(output_path.resolve())],
        )
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    create_fixture(args.output)
    print(f"Created dbt test fixture at {args.output}")


if __name__ == "__main__":
    main()
