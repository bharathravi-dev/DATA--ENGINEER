# 08: Security, RBAC and Governance

> In Snowflake, privileges go to roles, roles go to users and other roles, and policies decide which rows and column values each role sees. Get the hierarchy right once and every tool inherits it.

**Code:** [project/labs/lab_08_rbac_policies.py](project/labs/lab_08_rbac_policies.py) · real SQL: [project/snowflake_sql/08_rbac_and_policies.sql](project/snowflake_sql/08_rbac_and_policies.sql)

---

## 1. The role hierarchy
```
ACCOUNTADMIN
├── SECURITYADMIN ── USERADMIN          (manage grants / users and roles)
└── SYSADMIN                            (owns databases and warehouses)
    ├── DATA_ENGINEER ── LOADER         (DATA_ENGINEER inherits LOADER's privileges)
    ├── ANALYST
    └── SOUTH_MANAGER ── ANALYST        (inherits ANALYST)
```
```
  ravi     DATA_ENGINEER  -> ['DATA_ENGINEER', 'LOADER']
  meera    SOUTH_MANAGER  -> ['ANALYST', 'SOUTH_MANAGER']
  etl_svc  INSERT  RAW.ORDER_EVENTS   ALLOWED
  etl_svc  SELECT  MARTS.ORDERS       denied
  ravi     INSERT  RAW.ORDER_EVENTS   ALLOWED       ← inherited from LOADER
  meera    USAGE   WH_TRANSFORM       denied
```
| Rule | Why |
|---|---|
| Grant privileges to roles, never to users | Joiners/leavers become one role grant |
| Roll custom roles up to SYSADMIN | Admins can manage what the roles create |
| Don't use ACCOUNTADMIN for daily work | Blast radius; MFA on it |
| Separate access roles (privileges on objects) and functional roles (jobs) | Scales to hundreds of objects |
| `FUTURE GRANTS` | New tables in a schema get the grant automatically |
| Service users | Key-pair or OAuth, no passwords; network policies |

## 2. Row and column security
```
SELECT * FROM MARTS.ORDERS as each user (row access + masking policies):
  ceo      [(1, 'Pune', '98******10'), (2, 'Chennai', '91******80'), (3, 'Bengaluru', '99******55')]
  meera    [(2, 'Chennai', '91******80'), (3, 'Bengaluru', '99******55')]
  ravi     ERROR Object 'MARTS.ORDERS' does not exist or not authorized.
```
| Feature | Does | Edition |
|---|---|---|
| Masking policy | Rewrites a column's value per role at query time (`CASE WHEN IS_ROLE_IN_SESSION(...)`) | Enterprise |
| Row access policy | Boolean per row, usually via a mapping table | Enterprise |
| Tag-based masking | Attach a policy to a tag (`pii = 'phone'`) so every tagged column is masked | Enterprise |
| Secure views | Hide the view definition; needed for sharing | All |
| Projection / aggregation policies | Allow a column only in aggregates; minimum group sizes | Enterprise |
| Access history | Who read which columns (`ACCESS_HISTORY`) | Enterprise |
Note "does not exist or not authorized": Snowflake doesn't reveal whether an object exists to a role that can't see it.

## 3. Account security
Network policies (IP allow lists), private connectivity (PrivateLink), SSO (SAML/OAuth), MFA, key-pair auth for services, Tri-Secret Secure (customer-managed key, Business Critical), and the Trust Center for posture checks. **Horizon** is the umbrella name for governance features (catalog, lineage, classification, policies).

## Check yourself
1. Why does a Snowflake error say "does not exist or not authorized" instead of "access denied"?
2. Where should the list of cities each manager can see live?
3. What's the risk of a policy using `CURRENT_ROLE()` versus `IS_ROLE_IN_SESSION()`?

---

**Next:** [09: Time Travel, Cloning and Data Sharing](09-time-travel-cloning-sharing.md)
