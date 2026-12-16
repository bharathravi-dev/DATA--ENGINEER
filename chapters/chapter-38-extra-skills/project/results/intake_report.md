# FoodRun partner intake report

load_id `2c6043c6ca61` at 2026-12-16T03:46:16+00:00

## Files

- SFTP pulled 3 files; second pull skipped 3 already-loaded files; a still-uploading file was skipped (['partner_orders_2026-12-16.xlsx']); a corrupted file was rejected (['settlement_20261216.dat']); unknown host key: refused (HostKeyNotVerifiable)
- Excel: 101 orders kept; skipped {'blank': 14, 'subtotal': 3, 'footnote': 1}; parsed total 139,225.73 vs Grand Total 139,225.73
- Legacy CSV: encoding cp1252, delimiter ';', 60 refunds, 2 card numbers masked in free text
- Fixed-width: business date 20261215, 120 records, total INR 271,935.23

## Checks

- [x] excel reconciles to Grand Total
- [x] settlement trailer count
- [x] settlement trailer amount
- [x] no card numbers stored
- [x] order ids unique

**PUBLISHED**

## Net partner orders by city

| city | orders | net INR |
|---|---:|---:|
| Bengaluru | 38 | 49,413.54 |
| Chennai | 29 | 41,551.26 |
| Hyderabad | 34 | 39,631.12 |

Load log entry hash: `50372fa02e19e310...` (chain intact: True)
