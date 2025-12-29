# Data Loader for Vaccination Database

## Quick Start Guide

This script loads vaccination data from Excel files into your MySQL database.

### Step 1: Prerequisites

1. ✅ Run `sql_schema.sql` in MySQL Workbench to create the database
2. ✅ **Fix MySQL Authentication:**  
   Run `fix_mysql_auth.sql` in MySQL Workbench
   - This fixes the `caching_sha2_password` authentication issue
   - Creates a new user `vaccine_loader` with compatible authentication
3. ✅ Create `.env` file with your MySQL credentials:

```bash
# Copy the example file
copy .env.example .env

# Edit .env and use the new credentials:
DB_USER=vaccine_loader
DB_PASSWORD=your_chosen_password
```

### Step 2: Test Connection

```bash
python data_loader.py --test-connection
```

Expected output: `✓ Connection test successful!`

### Step 3: Load Data

```bash
python data_loader.py
```

The script will:

- Extract dimensions (countries, vaccines, diseases) from Excel files
- Load all fact tables (coverage, incidence, cases, introduction, schedule)
- Display progress and summary

**Load Time**: ~2-5 minutes for typical datasets

### Step 4: Verify

Run this query in MySQL Workbench:

```sql
SELECT 'Coverage' as table, COUNT(*) as rows FROM fact_coverage
UNION ALL SELECT 'Incidence', COUNT(*) FROM fact_incidence
UNION ALL SELECT 'Cases', COUNT(*) FROM fact_cases;
```

### Step 5: Run PowerBI Queries

Now you can execute queries from `powerbi_queries.sql`!

---

## Files Created

- **data_loader.py** - Main ETL script
- **data_loader_guide.md** - Detailed user guide (in artifacts)

## Need Help?

See the detailed guide in artifacts or check troubleshooting section in data_loader_guide.md

## Next Steps

1. Connect PowerBI to your database
2. Run analytical queries from `powerbi_queries.sql`
3. Use Flask API (`flask_api_backend.py`) for REST access
