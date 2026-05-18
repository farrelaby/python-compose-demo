# CSV Import Compose Demo

This demo shows Docker Compose as infrastructure glue: a shared input folder, a Python worker that imports CSV files, PostgreSQL for storage, and Adminer for visual inspection.

## Architecture

```mermaid
graph TD
    A[shared input folder] --> B[Python worker container]
    B --> C[PostgreSQL container]
    D[Adminer container] --> C
```

## Services

- PostgreSQL stores the imported rows.
- Adminer lets you inspect the database in a browser.
- Python worker polls `/input`, imports new CSV files, and moves processed files to `/processed`.

## Run it

```bash
docker compose up --build
```

## Open Adminer

Use these connection values:

- System: PostgreSQL
- Server: `postgres`
- Username: `demo`
- Password: `demo`
- Database: `demo`

The important Compose networking lesson is that the worker connects to `postgres`, not `localhost`.

## Demo flow

1. Start the stack.
2. Open Adminer at `http://localhost:8080`.
3. Drop a CSV into `input/`.
4. Watch the worker logs show the import.
5. Refresh Adminer and inspect the rows.

## Sample CSV

The included sample file is:

```csv
id,name
1,Alice
2,Bob
```

## What gets demonstrated

- Multi-container orchestration
- Internal service networking
- Shared volumes
- Automated background processing
- Persistent database storage
