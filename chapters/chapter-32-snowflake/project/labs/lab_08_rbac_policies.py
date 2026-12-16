"""Lab 08: Snowflake access control, resolved in Python.

Models the rules behind RBAC questions:
- privileges are granted to ROLES, roles to users and to other roles (inheritance)
- a user acts with one primary role (plus secondary roles if enabled); what the
  role and every role below it hold is what the user can do
- system roles: ACCOUNTADMIN > SECURITYADMIN > USERADMIN; SYSADMIN owns objects;
  custom roles should roll up to SYSADMIN
- masking policies decide per column at query time; row access policies decide per row
The same setup as real SQL: snowflake_sql/08_rbac_and_policies.sql.
"""
from __future__ import annotations

GRANTS_ROLE_TO_ROLE = {                 # child -> parents (child is granted to parent)
    "ANALYST": ["SYSADMIN", "SOUTH_MANAGER"], "DATA_ENGINEER": ["SYSADMIN"], "SOUTH_MANAGER": ["SYSADMIN"],
    "LOADER": ["DATA_ENGINEER"], "SYSADMIN": ["ACCOUNTADMIN"], "SECURITYADMIN": ["ACCOUNTADMIN"],
    "USERADMIN": ["SECURITYADMIN"],
}
PRIVS = {
    "LOADER": {("INSERT", "RAW.*"), ("USAGE", "WH_LOAD")},
    "DATA_ENGINEER": {("CREATE TABLE", "CORE"), ("SELECT", "RAW.*"), ("SELECT", "CORE.*"), ("USAGE", "WH_TRANSFORM")},
    "ANALYST": {("SELECT", "MARTS.*"), ("USAGE", "WH_BI")},
    "SOUTH_MANAGER": set(),
    "SYSADMIN": {("CREATE DATABASE", "ACCOUNT")},
}
USERS = {"ravi": "DATA_ENGINEER", "meera": "SOUTH_MANAGER", "etl_svc": "LOADER", "ceo": "ANALYST"}


def roles_below(role: str) -> set[str]:
    """A role inherits every role granted to it."""
    below, todo = {role}, [role]
    while todo:
        r = todo.pop()
        for child, parents in GRANTS_ROLE_TO_ROLE.items():
            if r in parents and child not in below:
                below.add(child)
                todo.append(child)
    return below


def can(user: str, priv: str, obj: str) -> bool:
    for r in roles_below(USERS[user]):
        for p, o in PRIVS.get(r, set()):
            if p == priv and (o == obj or (o.endswith(".*") and obj.startswith(o[:-1]))):
                return True
    return False


ROWS = [  # MARTS.ORDERS
    {"order_id": 1, "city": "Pune", "phone": "9876543210", "amount": 450},
    {"order_id": 2, "city": "Chennai", "phone": "9123456780", "amount": 320},
    {"order_id": 3, "city": "Bengaluru", "phone": "9988776655", "amount": 610},
]
ROW_ACCESS = {"SOUTH_MANAGER": {"Chennai", "Bengaluru", "Hyderabad"}}     # mapping table


def mask_phone(value: str, role: str) -> str:            # CREATE MASKING POLICY phone_mask ...
    return value if role in ("DATA_ENGINEER", "ACCOUNTADMIN") else value[:2] + "******" + value[-2:]


def row_allowed(row: dict, role: str) -> bool:           # CREATE ROW ACCESS POLICY city_policy ...
    if role in ("ANALYST", "SYSADMIN", "ACCOUNTADMIN"):
        return True
    return row["city"] in ROW_ACCESS.get(role, set())    # unknown role -> no rows


def select_orders(user: str) -> list[dict]:
    role = USERS[user]
    if not can(user, "SELECT", "MARTS.ORDERS"):
        raise PermissionError(f"{user} ({role}): Object 'MARTS.ORDERS' does not exist or not authorized.")
    return [{**r, "phone": mask_phone(r["phone"], role)} for r in ROWS if row_allowed(r, role)]


def main() -> dict:
    print("roles a user acts with (primary role + everything below it):")
    for u, r in USERS.items():
        print(f"  {u:8} {r:14} -> {sorted(roles_below(r))}")
    print("\nchecks:")
    checks = [("etl_svc", "INSERT", "RAW.ORDER_EVENTS"), ("etl_svc", "SELECT", "MARTS.ORDERS"),
              ("ravi", "INSERT", "RAW.ORDER_EVENTS"), ("ravi", "SELECT", "CORE.ORDERS"),
              ("meera", "SELECT", "MARTS.ORDERS"), ("meera", "USAGE", "WH_TRANSFORM")]
    res = {}
    for u, p, o in checks:
        res[(u, p, o)] = can(u, p, o)
        print(f"  {u:8} {p:7} {o:18} {'ALLOWED' if res[(u, p, o)] else 'denied'}")
    print("\nSELECT * FROM MARTS.ORDERS as each user (row access + masking policies):")
    for u in ["ceo", "meera", "ravi", "etl_svc"]:
        try:
            rows = select_orders(u)
            print(f"  {u:8} {[(r['order_id'], r['city'], r['phone']) for r in rows]}")
        except PermissionError as e:
            print(f"  {u:8} ERROR {e}")
    return res


if __name__ == "__main__":
    main()
