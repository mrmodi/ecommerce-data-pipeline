import csv

from datetime import datetime

from src.incremental.watermark_manager import (
    is_incremental_record,
)


def extract_customers(
    file_path,
    watermark,
    replay=False,
):

    extracted = []
    filtered_count = 0
    total_records = 0

    with open(
        file_path,
        "r",
        encoding="utf-8",
        newline="",
    ) as file:

        reader = csv.DictReader(file)

        for row_number, record in enumerate(
            reader,
            start=1,
        ):

            total_records += 1

            try:

                updated_at = datetime.fromisoformat(
                    record["updated_at"]
                )

                customer_id = int(
                    record["customer_id"]
                )

                if updated_at.tzinfo is not None:

                    raise ValueError(
                        "Unexpected timezone-aware timestamp"
                    )

                if customer_id <= 0:

                    raise ValueError(
                        "Invalid customer ID"
                    )

            except (
                ValueError,
                TypeError,
                KeyError,
            ) as error:

                raise RuntimeError(
                    f"Invalid extraction boundary "
                    f"at source row {row_number}: {error}"
                ) from error

            if not replay:

                if not is_incremental_record(
                    updated_at,
                    customer_id,
                    watermark,
                ):

                    filtered_count += 1

                    continue

            extracted.append({

                "source_row_number":
                    row_number,

                "customer_id":
                    customer_id,

                "updated_at":
                    updated_at,

                "raw_payload":
                    record,

            })

    extracted.sort(
        key=lambda record: (
            record["updated_at"],
            record["customer_id"],
        )
    )

    upper_watermark = None

    if extracted:

        last_record = extracted[-1]

        upper_watermark = {

            "updated_at":
                last_record["updated_at"],

            "record_key":
                last_record["customer_id"],

        }

    return {

        "total_records":
            total_records,

        "extracted_records":
            len(extracted),

        "filtered_records":
            filtered_count,

        "records":
            extracted,

        "upper_watermark":
            upper_watermark,

    }