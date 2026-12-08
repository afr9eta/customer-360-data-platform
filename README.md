# Customer 360 Enterprise Data Platform

A small data engineering project that brings customer profiles, orders, payment transactions and support tickets into a single customer-level dataset. The main problem is not just joining tables: orders, payments and tickets have different grains, so a direct join can inflate sales and support metrics.

The pipeline validates source records, separates rejected rows and aggregates each activity stream before joining it to the customer dimension. The resulting table can be used for customer segmentation and reporting.

## Architecture

```mermaid
flowchart LR
    A[Customers CSV] --> E[Ingestion and validation]
    B[Orders CSV] --> E
    C[Transactions CSV] --> E
    D[Support CSV] --> E
    E --> F[Clean SQLite tables]
    E --> R[Rejected records]
    F --> G[Customer-level SQL model]
    G --> H[CSV exports and HTML dashboard]
```

## Run locally

Python 3.10 or newer is sufficient; no external packages or cloud account are needed.

```bash
python src/pipeline.py
python -m unittest discover -s tests -v
```

Open `outputs/dashboard.html` in your browser. To use other input files with the same schema, run `python src/pipeline.py --raw path/to/input --out path/to/output`.

## Sample results

| Metric | Value |
| --- | ---: |
| Customers | 60 |
| Customers with completed purchases | 59 |
| Completed order value | USD 35,148.53 |
| Paid transactions | USD 35,148.53 |
| Open support tickets | 27 |
| Rejected source records | 8 |

All input records are synthetic. Amounts are stored as integer cents to avoid rounding issues. These figures are from the included snapshot, not an external business dataset.

## Repository layout

```text
customer-360-data-platform/
├── data/raw/          # Four sample CSV feeds
├── src/pipeline.py    # Ingestion, validation and reporting
├── sql/               # Customer-level analytical model
├── databricks/        # Optional Gold-layer Spark SQL example
├── tests/             # Data integrity and reconciliation tests
├── docs/              # Data dictionary and cloud design
├── outputs/           # Example generated reports and CSV files
└── README.md
```

## Design decisions

- The customer ID is the canonical identity. Email is normalized but not used to merge people.
- The first valid row for a primary key is retained; subsequent rows are recorded as duplicates. Production systems should define a timestamp-based conflict policy.
- Payments and order totals remain separate measures. The sample has one payment per completed order; real deployments must handle partial payments, refunds and reversals.
- Each feed is aggregated at customer grain before joining. This prevents multiplication of order amounts when a customer has multiple support tickets.
- Snapshot loads are repeatable. Incremental ingestion and slowly changing dimensions are future extensions.

## Cloud deployment design

The local implementation uses Python, SQLite and SQL. A proposed Azure deployment replaces the local ingestion and storage with Azure Data Factory, ADLS Gen2 and Azure Databricks. A Spark SQL example for the Gold layer is included, along with a proposed Power BI model. The Azure services and Power BI report have not been deployed or tested in this version.

See [data dictionary](docs/data_dictionary.md) and [Azure deployment design](docs/azure_design.md) for more details.

## References

- [Azure Data Factory documentation](https://learn.microsoft.com/en-us/azure/data-factory/)
- [Azure Databricks medallion architecture](https://learn.microsoft.com/en-us/azure/databricks/lakehouse/medallion)
- [Power BI star schema guidance](https://learn.microsoft.com/en-us/power-bi/guidance/star-schema)
- [SQLite documentation](https://www.sqlite.org/docs.html)
