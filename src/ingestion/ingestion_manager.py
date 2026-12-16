
"""Coordinate source extraction and PostgreSQL staging ingestion."""

from src.config.settings import (
    CUSTOMERS_FILE,
    ORDERS_FILE,
    ORDER_ITEMS_FILE,
    PAYMENTS_FILE,
    DB_BATCH_SIZE,
)

from src.database.transaction import database_transaction

from src.database.audit import (
    start_pipeline_run,
    start_batch,
    finish_batch,
    finish_pipeline_run,
    update_batch_staging_progress,
    update_pipeline_ingestion_progress
)

from src.extraction.csv_extractor import extract_csv_chunks
from src.extraction.json_extractor import extract_json_batches
from src.extraction.api_extractor import extract_api_pages
from src.extraction.jsonl_extractor import extract_jsonl_batches

from src.ingestion.staging_loader import (
    CUSTOMER_COLUMNS,
    ORDER_ITEM_COLUMNS,
    load_csv_batch,
    load_json_batch,
    load_api_page,
    load_jsonl_batch,
)

from src.utils.logger import setup_logger



def create_checkpoint(
    source_type,
    records_staged,
    source_end_row=None,
    page_number=None,
):
    """Create a checkpoint for completed staging ingestion."""

    checkpoint = {
        "stage": "staging",
        "staging_completed": True,
        "source_type": source_type,
        "records_staged": records_staged,
    }

    if source_type == "API":
        checkpoint["page_number"] = page_number
    else:
        checkpoint["source_end_row"] = source_end_row

    return checkpoint


def process_batch(
    run_id,
    batch_number,
    source_name,
    source_type,
    source_location,
    records_extracted,
    loader,
    loader_kwargs,
    source_start_row=None,
    source_end_row=None,
    page_number=None,
):
    """Load one batch and atomically record staging progress."""

    logger = setup_logger()

    batch_id = start_batch(
        run_id=run_id,
        batch_number=batch_number,
        source_name=source_name,
        source_type=source_type,
        source_location=source_location,
        batch_size=records_extracted,
        source_start_row=source_start_row,
        source_end_row=source_end_row,
        page_number=page_number,
    )

    try:
        with database_transaction() as conn:

            records_staged = loader(
                conn=conn,
                batch_id=batch_id,
                **loader_kwargs,
            )

            checkpoint = create_checkpoint(
                source_type=source_type,
                records_staged=records_staged,
                source_end_row=source_end_row,
                page_number=page_number,
            )

            update_batch_staging_progress(
                conn=conn,
                batch_id=batch_id,
                records_extracted=records_extracted,
                records_staged=records_staged,
                checkpoint=checkpoint,
            )

    except Exception as error:

        logger.error(
            "Batch %s failed: %s",
            batch_id,
            type(error).__name__,
        )

        try:
            finish_batch(
                batch_id=batch_id,
                status="Failed",
                records_extracted=records_extracted,
                records_staged=0,
                error_message=type(error).__name__,
            )

        except Exception as audit_error:
            logger.error(
                "Unable to record failure for batch %s: %s",
                batch_id,
                type(audit_error).__name__,
            )

        raise


    logger.info(
        "Batch %s staged successfully: %s records",
        batch_id,
        records_staged,
    )

    return records_staged


def ingest_csv_source(
    run_id,
    batch_number,
    file_path,
    table_name,
    data_columns,
):
    """Extract CSV chunks and load smaller database batches."""

    total_staged = 0
    start_row = 1

    for chunk in extract_csv_chunks(file_path):

        for offset in range(0, len(chunk), DB_BATCH_SIZE):

            batch_df = chunk.iloc[
                offset:offset + DB_BATCH_SIZE
            ]

            records_extracted = len(batch_df)
            end_row = start_row + records_extracted - 1

            batch_number += 1

            records_staged = process_batch(
                run_id=run_id,
                batch_number=batch_number,
                source_name=table_name,
                source_type="CSV",
                source_location=str(file_path),
                records_extracted=records_extracted,
                loader=load_csv_batch,
                loader_kwargs={
                    "table_name": table_name,
                    "chunk": batch_df,
                    "data_columns": data_columns,
                    "source_file": file_path.name,
                    "start_row": start_row,
                },
                source_start_row=start_row,
                source_end_row=end_row,
            )

            total_staged += records_staged
            start_row = end_row + 1

    return batch_number, total_staged


def ingest_json_source(run_id, batch_number):
    """Extract and load streaming JSON order batches."""

    total_staged = 0

    for batch in extract_json_batches(ORDERS_FILE):

        batch_number += 1

        records_staged = process_batch(
            run_id=run_id,
            batch_number=batch_number,
            source_name="orders",
            source_type="JSON",
            source_location=str(ORDERS_FILE),
            records_extracted=len(batch),
            loader=load_json_batch,
            loader_kwargs={
                "batch": batch,
                "source_file": ORDERS_FILE.name,
            },
            source_start_row=batch[0]["source_row_number"],
            source_end_row=batch[-1]["source_row_number"],
        )

        total_staged += records_staged

    return batch_number, total_staged


def ingest_api_source(run_id, batch_number):
    """Extract API pages and load product records."""

    total_staged = 0
    source_endpoint = "/products"

    for page_data in extract_api_pages():

        batch_number += 1

        records_staged = process_batch(
            run_id=run_id,
            batch_number=batch_number,
            source_name="products",
            source_type="API",
            source_location=source_endpoint,
            records_extracted=len(page_data["data"]),
            loader=load_api_page,
            loader_kwargs={
                "page_data": page_data,
                "source_endpoint": source_endpoint,
            },
            page_number=page_data["page"],
        )

        total_staged += records_staged

    return batch_number, total_staged


def ingest_jsonl_source(run_id, batch_number):
    """Extract and load JSONL payment batches."""

    total_staged = 0

    for batch in extract_jsonl_batches(PAYMENTS_FILE):

        batch_number += 1

        records_staged = process_batch(
            run_id=run_id,
            batch_number=batch_number,
            source_name="payments",
            source_type="JSONL",
            source_location=str(PAYMENTS_FILE),
            records_extracted=len(batch),
            loader=load_jsonl_batch,
            loader_kwargs={
                "batch": batch,
                "source_file": PAYMENTS_FILE.name,
            },
            source_start_row=batch[0]["source_row_number"],
            source_end_row=batch[-1]["source_row_number"],
        )

        total_staged += records_staged

    return batch_number, total_staged


def run_ingestion():
    """Execute ingestion for all five source datasets."""

    logger = setup_logger()

    run_id = start_pipeline_run(load_type="Full")

    batch_number = 0
    source_counts = {}

    logger.info("Ingestion started for run %s", run_id)

    try:
        # 1. Customers CSV
        batch_number, source_counts["customers"] = ingest_csv_source(
            run_id=run_id,
            batch_number=batch_number,
            file_path=CUSTOMERS_FILE,
            table_name="customers",
            data_columns=CUSTOMER_COLUMNS,
        )

        update_pipeline_ingestion_progress(run_id)

        # 2. Products API
        batch_number, source_counts["products"] = ingest_api_source(
            run_id,
            batch_number,
        )

        update_pipeline_ingestion_progress(run_id)

        # 3. Orders JSON
        batch_number, source_counts["orders"] = ingest_json_source(
            run_id,
            batch_number,
        )

        update_pipeline_ingestion_progress(run_id)

        # 4. Order items CSV
        batch_number, source_counts["order_items"] = ingest_csv_source(
            run_id=run_id,
            batch_number=batch_number,
            file_path=ORDER_ITEMS_FILE,
            table_name="order_items",
            data_columns=ORDER_ITEM_COLUMNS,
        )

        update_pipeline_ingestion_progress(run_id)

        # 5. Payments JSONL
        batch_number, source_counts["payments"] = ingest_jsonl_source(
            run_id,
            batch_number,
        )

        progress = update_pipeline_ingestion_progress(run_id)

        total_staged = sum(source_counts.values())

        if total_staged != progress["records_staged"]:
            raise ValueError(
                "Source and audit staging counts do not match."
            )

        if batch_number != progress["total_batches"]:
            raise ValueError(
                "Source and audit batch counts do not match."
            )

    
    except Exception as error:

        logger.error(
            "Ingestion failed for run %s: %s",
            run_id,
            type(error).__name__,
        )

        try:
            progress = update_pipeline_ingestion_progress(run_id)

            finish_pipeline_run(
                run_id=run_id,
                status="Failed",
                error_message=type(error).__name__,
                **progress,
            )

        except Exception as audit_error:
            logger.error(
                "Unable to record failure for run %s: %s",
                run_id,
                type(audit_error).__name__,
            )

        raise


    logger.info(
        "Staging ingestion completed for run %s: "
        "%s records across %s batches",
        run_id,
        total_staged,
        batch_number,
    )

    return {
        "run_id": run_id,
        "source_counts": source_counts,
        "total_staged": total_staged,
        "total_batches": batch_number,
        "staging_completed": True,
    }
