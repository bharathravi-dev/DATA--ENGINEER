-- 02_load_dim_date.sql: generate calendar days (idempotent: existing dates are skipped)
INSERT INTO dw.dim_date
SELECT TO_CHAR(d, 'YYYYMMDD')::INT,
       d::DATE,
       EXTRACT(YEAR FROM d)::INT,
       EXTRACT(QUARTER FROM d)::INT,
       EXTRACT(MONTH FROM d)::INT,
       TO_CHAR(d, 'FMMonth'),
       TO_CHAR(d, 'YYYY-MM'),
       TO_CHAR(d, 'FMDay'),
       CASE WHEN EXTRACT(ISODOW FROM d) IN (6, 7) THEN 'Weekend' ELSE 'Weekday' END,
       EXTRACT(YEAR FROM d)::INT + CASE WHEN EXTRACT(MONTH FROM d) >= 4 THEN 1 ELSE 0 END
FROM GENERATE_SERIES(DATE '2025-01-01', DATE '2027-12-31', INTERVAL '1 day') AS d
ON CONFLICT (date_key) DO NOTHING;

INSERT INTO dw.etl_run_log (load_date, step, rows_affected)
SELECT :'load_date', 'dim_date', COUNT(*) FROM dw.dim_date;
