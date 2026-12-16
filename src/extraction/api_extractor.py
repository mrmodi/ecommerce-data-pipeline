"""REST API extraction with pagination and retry handling."""

import time
import requests

from src.config.settings import (
    API_PAGE_SIZE,
    API_MAX_PAGE_SIZE,
    API_TIMEOUT
)

from src.config.environment import get_environment_config
from src.config.validators import validate_positive_integer
from src.utils.logger import setup_logger
from src.utils.exceptions import ExtractionError


MAX_RETRIES = 3
RETRYABLE_STATUS_CODES = (429, 500, 502, 503, 504)
PRODUCTS_ENDPOINT = "/products"


def fetch_api_page(
    session,
    url,
    params,
    timeout=API_TIMEOUT,
    max_retries=MAX_RETRIES
):
    """Fetch one API page with limited retries."""

    logger = setup_logger()

    for attempt in range(max_retries + 1):

        retry_after = None

        try:
            response = session.get(url,params=params,timeout=timeout)

            
            if response.status_code not in RETRYABLE_STATUS_CODES:
                response.raise_for_status()

            if response.status_code != 200:
                raise ExtractionError(
                      f"Unexpected API status: {response.status_code}. "
                      "Expected HTTP 200."
                )

            return response.json()


            retry_after = response.headers.get("Retry-After")

            failure_reason = f"HTTP {response.status_code}"

        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError
        ) as error:

            failure_reason = type(error).__name__

        except requests.exceptions.RequestException as error:

            raise ExtractionError(
                f"API request failed: {type(error).__name__}"
            ) from error

        if attempt == max_retries:
            raise ExtractionError(
                f"API request failed after {attempt + 1} "
                f"attempts: {failure_reason}"
            )

        delay = 2 ** attempt

        if retry_after and retry_after.isascii() and retry_after.isdigit():
            delay = max(delay, int(retry_after))

        logger.warning(
            "API request failed: %s. Retry %s/%s in %s seconds",
            failure_reason,
            attempt + 1,
            max_retries,
            delay
        )

        time.sleep(delay)

def extract_api_pages(page_size=API_PAGE_SIZE):
    """Yield each page of the products API as its complete response dict.

    This is a generator: nothing runs until the first page is requested.
    Each page is validated (structure and page number) before it is yielded,
    and the page number advances only after the current page was fetched and
    processed. When the last page is reached, the extracted record count is
    checked against the total the API advertised. Any failure is raised as
    ExtractionError with the original exception chained. Logs hold counts
    only, never record contents.
    """
    logger = setup_logger()
    page_number = 1
    total_records = 0
    total_pages_extracted = 0

    try:
        validate_positive_integer("API_PAGE_SIZE", page_size)
        if page_size > API_MAX_PAGE_SIZE:
            raise ValueError(f"API_PAGE_SIZE must not exceed {API_MAX_PAGE_SIZE}.")

        config = get_environment_config()
        url = config["API_BASE_URL"].rstrip("/") + PRODUCTS_ENDPOINT

        logger.info("API extraction started: %s (page size %s)", PRODUCTS_ENDPOINT, page_size)

        advertised_total = None
        advertised_pages = None
        with requests.Session() as session:
            while True:
              params = {"page": page_number, "limit": page_size}
              data = fetch_api_page(session, url, params)

              if not isinstance(data, dict):
                    raise ValueError("API response must be a JSON object.")
              records = data.get("data")
              meta = data
              if not isinstance(records, list):
                    raise ValueError("API response is missing a valid data list.")

              for key in ("page", "total_pages", "total_records"):
                 if not isinstance(meta.get(key), int) or isinstance(meta.get(key), bool):
                        raise ValueError(f"API pagination field {key} is invalid.")

              if meta["page"] != page_number:
                    raise ValueError(
                        f"API returned page {meta['page']}, expected {page_number}."
                    )
              if len(records) > page_size:
                    raise ValueError("API returned more records than the page size.")

              if meta.get("returned_records") != len(records):
                raise ValueError("API returned record count does not match actual records.")

              if meta["total_records"] < 0 or meta["total_pages"] < 1:
                 raise ValueError("Invalid API pagination totals.")
              
              if advertised_total is None:
                   advertised_total = meta["total_records"]
                   advertised_pages = meta["total_pages"]

              elif (advertised_total != meta["total_records"]  or advertised_pages != meta["total_pages"]):
               raise ValueError(
                 "API advertised record count changed during extraction.")
              
              total_records += len(records)
              total_pages_extracted += 1

              logger.info("Page %s of %s extracted: %s records",
                            page_number, meta["total_pages"], len(records))
              yield data

              if page_number >= meta["total_pages"]:
               break
              page_number += 1

        if total_records != advertised_total:
            raise ValueError(
                f"Extracted {total_records} records but the API advertised {advertised_total}."
            )
        logger.info("API extraction completed: %s pages, %s records",
                    total_pages_extracted, total_records)

    except Exception as error:
        logger.error(
            "API extraction failed at page %s (%s pages, %s records): %s",
            page_number, total_pages_extracted,
            total_records, type(error).__name__
        )

        raise ExtractionError(
            f"API extraction failed at page {page_number}: "
            f"{type(error).__name__}"
        ) from error   
     