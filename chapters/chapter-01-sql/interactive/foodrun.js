/* FoodRun: the made-up food-delivery app used across the SQL lessons.
   One source of truth for the data, a SQL script generator for several databases,
   and a SQL playground widget that runs real SQLite in the browser (sql.js).
   Pages define the CSS variables --bg --ink --mut --line --pan --card --acc --bad. */
(function(){
"use strict";
const T={
  restaurants:{about:'Restaurants listed on the app',cols:[
    ['restaurant_id','INT','PK'],['restaurant_name','VARCHAR(60)','NN'],['cuisine','VARCHAR(30)'],['city','VARCHAR(30)'],['rating','DECIMAL(2,1)'],['is_pure_veg','BOOLEAN']],
    rows:[[1,'Biryani Junction','Biryani','Hyderabad',4.4,0],[2,'Udupi Upahar','South Indian','Bangalore',4.6,1],[3,'Punjab Dhaba','North Indian','Bangalore',4.1,0],[4,'Slice Street','Pizza','Mumbai',3.9,0],[5,'Chennai Tiffins','South Indian','Chennai',4.5,1],[6,'Green Bowl','Salads','Mumbai',4.2,1]]},
  customers:{about:'People who order food',cols:[
    ['customer_id','INT','PK'],['customer_name','VARCHAR(50)','NN'],['email','VARCHAR(80)'],['city','VARCHAR(30)'],['signup_date','DATE']],
    rows:[[1,'Anil','anil@mail.com','Bangalore','2025-11-01'],[2,'Bhavna','bhavna@mail.com','Mumbai','2025-12-15'],[3,'Chetan','chetan@mail.com','Chennai','2026-01-07'],[4,'Deepa','deepa@mail.com','Bangalore','2026-01-20'],[5,'Farhan','farhan@mail.com','Hyderabad','2026-02-20'],[6,'Gita',null,'Mumbai','2026-02-02'],[7,'Harish',null,'Hyderabad','2026-03-01']]},
  delivery_partners:{about:'Riders who carry the food',cols:[
    ['partner_id','INT','PK'],['partner_name','VARCHAR(50)','NN'],['vehicle','VARCHAR(20)'],['city','VARCHAR(30)'],['joined_date','DATE']],
    rows:[[1,'Ramesh','Bike','Bangalore','2024-06-01'],[2,'Sana','Scooter','Mumbai','2025-01-15'],[3,'Vijay','Bike','Chennai','2025-03-10'],[4,'Kiran','Bike','Hyderabad','2025-08-01'],[5,'Imran','Cycle','Bangalore','2026-03-01']]},
  menu_items:{about:'Dishes each restaurant sells',cols:[
    ['item_id','INT','PK'],['restaurant_id','INT','FK:restaurants.restaurant_id'],['item_name','VARCHAR(60)','NN'],['category','VARCHAR(20)'],['price','DECIMAL(8,2)'],['is_veg','BOOLEAN']],
    rows:[[1,1,'Chicken Dum Biryani','Main',299,0],[2,1,'Veg Biryani','Main',249,1],[3,1,'Double Ka Meetha','Dessert',99,1],[4,2,'Masala Dosa','Main',90,1],[5,2,'Idli Vada','Main',70,1],[6,2,'Filter Coffee','Beverage',40,1],[7,3,'Butter Chicken','Main',349,0],[8,3,'Dal Makhani','Main',249,1],[9,3,'Butter Naan','Bread',45,1],[10,4,'Margherita Pizza','Main',299,1],[11,4,'Pepperoni Pizza','Main',449,0],[12,4,'Garlic Bread','Side',149,1],[13,5,'Pongal','Main',80,1],[14,5,'Ghee Roast Dosa','Main',120,1],[15,6,'Quinoa Salad','Main',329,1],[16,6,'Cold Pressed Juice','Beverage',149,1]]},
  orders:{about:'One row per order placed',cols:[
    ['order_id','INT','PK'],['customer_id','INT','FK:customers.customer_id'],['restaurant_id','INT','FK:restaurants.restaurant_id'],['partner_id','INT','FK:delivery_partners.partner_id'],['order_time','TIMESTAMP'],['status','VARCHAR(20)'],['payment_method','VARCHAR(10)'],['total_amount','DECIMAL(10,2)']],
    rows:[[101,1,2,1,'2026-03-01 08:15:00','DELIVERED','UPI',260],[102,1,3,1,'2026-03-01 20:40:00','DELIVERED','CARD',778],[103,2,4,2,'2026-03-02 13:05:00','DELIVERED','UPI',448],[104,3,5,3,'2026-03-02 09:00:00','DELIVERED','CASH',200],[105,4,2,null,'2026-03-03 19:30:00','CANCELLED','UPI',90],[106,7,1,4,'2026-03-04 21:10:00','DELIVERED','CARD',796],[107,2,4,2,'2026-03-05 22:00:00','DELIVERED','UPI',898],[108,6,4,2,'2026-03-06 12:30:00','DELIVERED','CASH',1046],[109,4,3,1,'2026-03-07 13:45:00','DELIVERED','UPI',339],[110,3,5,3,'2026-03-08 08:20:00','DELIVERED','UPI',320],[111,1,2,null,'2026-03-09 19:55:00','PREPARING','CARD',200],[112,7,1,4,'2026-03-09 20:30:00','OUT_FOR_DELIVERY','UPI',348]]},
  order_items:{about:'Which dishes are in each order (bridge table)',pk:['order_id','item_id'],cols:[
    ['order_id','INT','FK:orders.order_id'],['item_id','INT','FK:menu_items.item_id'],['quantity','INT','NN']],
    rows:[[101,4,2],[101,6,2],[102,7,1],[102,9,4],[102,8,1],[103,10,1],[103,12,1],[104,13,1],[104,14,1],[105,4,1],[106,1,2],[106,3,2],[107,11,2],[108,10,1],[108,11,1],[108,12,2],[109,8,1],[109,9,2],[110,14,2],[110,13,1],[111,4,1],[111,5,1],[111,6,1],[112,2,1],[112,3,1]]}
};
const ORDER=['restaurants','customers','delivery_partners','menu_items','orders','order_items'];

const TRICKY=[
  {t:'Customer with no orders',rows:'Farhan (customer 5)',tests:'LEFT JOIN, anti-join, COALESCE to show 0',sql:"SELECT c.customer_name, COUNT(o.order_id) AS orders\nFROM customers c\nLEFT JOIN orders o ON o.customer_id = c.customer_id\nGROUP BY c.customer_name\nORDER BY orders;"},
  {t:'Restaurant with no orders',rows:'Green Bowl (restaurant 6)',tests:'Anti-join, COUNT(*) vs COUNT(col)',sql:"SELECT r.restaurant_name\nFROM restaurants r\nWHERE NOT EXISTS (SELECT 1 FROM orders o WHERE o.restaurant_id = r.restaurant_id);"},
  {t:'Rider with no deliveries',rows:'Imran (partner 5, joined last)',tests:'LEFT JOIN from the right table',sql:"SELECT p.partner_name, COUNT(o.order_id) AS deliveries\nFROM delivery_partners p\nLEFT JOIN orders o ON o.partner_id = p.partner_id\nGROUP BY p.partner_name;"},
  {t:'NULL emails',rows:'Gita and Harish',tests:'IS NULL, COUNT(col) vs COUNT(*), COALESCE',sql:"SELECT COUNT(*) AS customers, COUNT(email) AS with_email\nFROM customers;"},
  {t:'Orders with no rider yet',rows:'Order 105 (cancelled) and 111 (preparing)',tests:'INNER vs LEFT JOIN, NOT IN with NULLs',sql:"SELECT o.order_id, o.status, p.partner_name\nFROM orders o\nLEFT JOIN delivery_partners p ON p.partner_id = o.partner_id\nWHERE o.partner_id IS NULL;"},
  {t:'Cancelled order',rows:'Order 105',tests:'Conditional aggregation, revenue that should not count',sql:"SELECT SUM(total_amount) AS all_orders,\n       SUM(CASE WHEN status = 'DELIVERED' THEN total_amount ELSE 0 END) AS delivered_revenue\nFROM orders;"},
  {t:'Tied prices',rows:'249: Veg Biryani and Dal Makhani; 299: Chicken Dum Biryani and Margherita Pizza',tests:'ROW_NUMBER vs RANK vs DENSE_RANK',sql:"SELECT item_name, price,\n       ROW_NUMBER() OVER (ORDER BY price DESC) AS row_num,\n       RANK()       OVER (ORDER BY price DESC) AS rnk,\n       DENSE_RANK() OVER (ORDER BY price DESC) AS dense_rnk\nFROM menu_items;"},
  {t:'One order, many items',rows:'Orders 102, 108 and 111 have 3 lines each',tests:'The join fan-out trap: totals counted twice',sql:"-- Wrong: total_amount repeats once per item line\nSELECT SUM(o.total_amount) AS inflated_total\nFROM orders o\nJOIN order_items oi ON oi.order_id = o.order_id;"},
  {t:'Stored total vs computed total',rows:'orders.total_amount vs SUM(price * quantity)',tests:'Reconciling data, a daily data-quality check',sql:"SELECT o.order_id, o.total_amount,\n       SUM(m.price * oi.quantity) AS computed\nFROM orders o\nJOIN order_items oi ON oi.order_id = o.order_id\nJOIN menu_items m ON m.item_id = oi.item_id\nGROUP BY o.order_id, o.total_amount;"},
  {t:'Orders still in progress',rows:'111 PREPARING, 112 OUT_FOR_DELIVERY',tests:'Filtering by status, IN lists, CASE',sql:"SELECT order_id, status\nFROM orders\nWHERE status NOT IN ('DELIVERED', 'CANCELLED');"}
];

/* ---------- SQL script for any supported database ---------- */
const lit=(v,type,d)=>{
  if(v===null)return 'NULL';
  if(type==='BOOLEAN')return d==='postgresql'?(v?'TRUE':'FALSE'):String(v);
  if(typeof v==='number')return String(v);
  if(type==='DATE'&&d==='oracle')return `DATE '${v}'`;
  if(type==='TIMESTAMP'&&d==='oracle')return `TIMESTAMP '${v}'`;
  return "'"+String(v).replace(/'/g,"''")+"'";
};
const typ=(t,d)=>{
  if(d==='mysql'&&t==='TIMESTAMP')return 'DATETIME';
  if(d==='oracle'){if(t==='INT')return 'NUMBER(10)';if(t.startsWith('VARCHAR'))return t.replace('VARCHAR','VARCHAR2');if(t==='BOOLEAN')return 'NUMBER(1)';if(t.startsWith('DECIMAL'))return t.replace('DECIMAL','NUMBER')}
  if(d==='sqlserver'){if(t==='BOOLEAN')return 'BIT';if(t==='TIMESTAMP')return 'DATETIME2'}
  return t;
};
const sql=(d='sqlite')=>{
  const out=[`-- FoodRun practice data (${d}). Safe to rerun: drops and recreates every table.`];
  [...ORDER].reverse().forEach(n=>out.push(d==='oracle'?`BEGIN EXECUTE IMMEDIATE 'DROP TABLE ${n}'; EXCEPTION WHEN OTHERS THEN NULL; END;\n/`:`DROP TABLE IF EXISTS ${n};`));
  ORDER.forEach(n=>{
    const t=T[n],defs=t.cols.map(([c,ty,x])=>{let s=`  ${c} ${typ(ty,d)}`;if(x==='PK')s+=' PRIMARY KEY';if(x==='NN')s+=' NOT NULL';if(x&&x.startsWith('FK:')){const [rt,rc]=x.slice(3).split('.');s+=` REFERENCES ${rt}(${rc})`}return s});
    if(t.pk)defs.push(`  PRIMARY KEY (${t.pk.join(', ')})`);
    out.push(`\nCREATE TABLE ${n} (\n${defs.join(',\n')}\n);`);
    const vals=t.rows.map(r=>'('+r.map((v,i)=>lit(v,t.cols[i][1],d)).join(', ')+')');
    if(d==='oracle')vals.forEach(v=>out.push(`INSERT INTO ${n} VALUES ${v};`));
    else out.push(`INSERT INTO ${n} VALUES\n  ${vals.join(',\n  ')};`);
  });
  if(d==='oracle')out.push('COMMIT;');
  out.push(`\n-- Check: SELECT COUNT(*) FROM orders;  -- should return ${T.orders.rows.length}`);
  return out.join('\n');
};

/* ---------- engine ---------- */
const LIB='https://cdnjs.cloudflare.com/ajax/libs/sql.js/1.10.3/sql-asm.js';
let SQL=null,db=null,loading=null;
const listeners=new Set();
const load=()=>loading||(loading=new Promise((res,rej)=>{
  if(window.initSqlJs)return res();
  const s=document.createElement('script');s.src=LIB;s.onload=res;s.onerror=()=>rej(new Error('The SQL engine could not load. Check your internet connection and reload.'));document.head.appendChild(s);
}).then(()=>initSqlJs()).then(S=>{SQL=S;fresh();return db}));
/* Extra tables a lesson can switch on with FR.addSetup(FR.EXTRA.name). They survive "Reset data". */
const EXTRA={
  customer_updates:`CREATE TABLE customer_updates (customer_id INT REFERENCES customers(customer_id), city VARCHAR(30), updated_at TIMESTAMP);
INSERT INTO customer_updates VALUES (1,'Bangalore','2026-01-01 10:00:00'),(1,'Mysore','2026-02-10 09:30:00'),(2,'Mumbai','2026-01-05 12:00:00'),(2,'Mumbai','2026-01-05 12:00:00'),(3,'Chennai','2026-01-07 08:00:00'),(3,'Madurai','2026-02-01 11:15:00'),(3,'Coimbatore','2026-03-01 18:45:00');`,
  referrals:`ALTER TABLE customers ADD COLUMN referred_by INT REFERENCES customers(customer_id);
UPDATE customers SET referred_by = 1 WHERE customer_id IN (2, 4);
UPDATE customers SET referred_by = 4 WHERE customer_id = 5;
UPDATE customers SET referred_by = 2 WHERE customer_id = 6;`,
  app_logins:`CREATE TABLE app_logins (customer_id INT REFERENCES customers(customer_id), login_date DATE);
INSERT INTO app_logins VALUES (1,'2026-03-01'),(1,'2026-03-02'),(1,'2026-03-03'),(1,'2026-03-05'),(1,'2026-03-06'),(2,'2026-03-01'),(2,'2026-03-03'),(3,'2026-03-02'),(3,'2026-03-03'),(3,'2026-03-04'),(3,'2026-03-05');`
};
const EXTRA_ABOUT={customer_updates:'Change log of customer cities, like CDC data: has an exact duplicate (customer 2) and several versions per customer (1 and 3)',referrals:'Adds customers.referred_by: who invited whom. Anil invited Bhavna and Deepa; Deepa invited Farhan; Bhavna invited Gita',app_logins:'Which days customers opened the app in March, with gaps (for streak problems)'};
const SETUP=[];
const addSetup=s=>{if(SETUP.includes(s))return;SETUP.push(s);if(db){db.exec(s);listeners.forEach(f=>f('setup'))}};
const fresh=()=>{if(db)db.close();db=new SQL.Database();db.run('PRAGMA foreign_keys=ON;');db.exec(sql('sqlite'));SETUP.forEach(s=>db.exec(s));listeners.forEach(f=>f())};
const tc=()=>db.exec('SELECT total_changes()')[0].values[0][0];
const exec=q=>{const c0=tc(),t0=performance.now();const r=db.exec(q);const ms=performance.now()-t0;return {sets:r,changed:tc()-c0,ms}};
const bare=q=>q.replace(/\/\*[\s\S]*?\*\//g,' ').replace(/--[^\n]*/g,' ').trim();
const query=q=>load().then(()=>{const r=db.exec(q);return r[0]||{columns:[],values:[]}});
const sameResult=(a,b,ordered)=>{
  const A=(a&&a.values)||[],B=(b&&b.values)||[];
  if(A.length!==B.length)return false;
  const norm=r=>r.map(v=>typeof v==='number'?Math.round(v*100)/100:v===null?'∅':String(v));
  const ka=A.map(r=>JSON.stringify(norm(r))),kb=B.map(r=>JSON.stringify(norm(r)));
  if(!ordered){ka.sort();kb.sort()}
  return ka.every((x,i)=>x===kb[i]);
};

/* ---------- widget ---------- */
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const HINTS=[
  [/no such column: ?(\S+)/i,m=>`There is no column called ${esc(m[1])}. Check the spelling, or which table it lives in (see the table list).`],
  [/no such table: ?(\S+)/i,m=>{let t=ORDER;try{t=db.exec("SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")[0].values.map(r=>r[0])}catch(e){}return `There is no table called ${esc(m[1])}. The tables here are: ${t.map(esc).join(', ')}.`}],
  [/ambiguous column name: ?(\S+)/i,m=>`Two joined tables both have ${esc(m[1])}. Put the table alias in front, like o.${esc(m[1])}.`],
  [/incomplete input/i,()=>'The statement ended too early. Look for a missing closing bracket or quote.'],
  [/near "(.*?)": syntax error/i,m=>`SQL got confused just before "${esc(m[1])}". A missing comma, quote or keyword is usual.`],
  [/misuse of window function/i,()=>'Window functions like RANK() or ROW_NUMBER() cannot go in WHERE, because WHERE runs before them. Compute the window in a CTE, then filter it in the outer query (lesson 10).'],
  [/misuse of aggregate/i,()=>'Aggregates like SUM() or COUNT() cannot go in WHERE. Filter them in HAVING instead (lesson 06).'],
  [/FOREIGN KEY constraint failed/i,(m,q)=>/\b(delete|drop)\b/i.test(q||'')&&!/\b(insert|update)\b/i.test(q||'')?'Other rows still point at the row you tried to delete (for example, order_items that belong to an order). Delete or change those child rows first. The foreign key protected the data.':'This row points to a parent row that does not exist (for example, an order for a customer_id that is not in customers). The foreign key protected the data.'],
  [/UNIQUE constraint failed:?\s*([\w.]+(?:,\s*[\w.]+)*)?|PRIMARY KEY/i,mm=>mm&&mm[1]?`Another row already has this value in <code>${esc(mm[1])}</code>. That column must be unique: it is a primary key or has a UNIQUE index or constraint.`:'A row with that key already exists. Primary keys and UNIQUE columns must not repeat.'],
  [/NOT NULL constraint failed/i,()=>'That column is NOT NULL, so it needs a value.'],
  [/CHECK constraint failed:?\s*(\S+)?/i,m=>`The new value breaks a CHECK rule${m&&m[1]?' ('+esc(m[1])+')':''}. A CHECK only lets in rows that pass its test, so fix the value or the rule.`],
  [/Cannot add a NOT NULL column with default value NULL/i,()=>'The table already has rows, and they would get NULL in the new NOT NULL column. Give the column a DEFAULT, for example ADD COLUMN x INTEGER NOT NULL DEFAULT 0.'],
  [/cannot drop (UNIQUE|PRIMARY KEY) column/i,m=>`SQLite can't drop a ${esc(m[1])} column. Rebuild the table without it (CREATE TABLE new AS SELECT ... then rename), which other databases do for you.`],
  [/cannot start a transaction within a transaction/i,()=>'A transaction is already open. Finish it with COMMIT or ROLLBACK first.'],
  [/no transaction is active/i,()=>'There is no open transaction to end. Start one with BEGIN first.']
];
let cssDone=false;
const css=()=>{if(cssDone)return;cssDone=true;const s=document.createElement('style');s.textContent=`
.frp{display:grid;gap:10px}
.frp-top{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.frp-top .sp{flex:1}
.frp-b{min-height:44px;padding:0 14px;border-radius:10px;border:1px solid var(--line2);background:var(--bg);color:var(--ink);font:600 15px "Inter",system-ui,sans-serif;cursor:pointer}
.frp-b:hover{background:var(--pan)}
.frp-b.run{background:var(--acc);border-color:var(--acc);color:#1f1a12}
.frp-b:disabled{opacity:.4;cursor:default}
.frp-b:focus-visible,.frp-ed:focus-visible,.frp-ex button:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
.frp-st{font-size:13px;color:var(--mut);white-space:nowrap}
.frp-ex{display:flex;flex-wrap:wrap;gap:6px}
.frp-ex button{min-height:36px;padding:0 12px;border-radius:99px;border:1px solid var(--line);background:var(--card);color:var(--ink);font:600 13px "Inter",system-ui,sans-serif;cursor:pointer}
.frp-ex button:hover{border-color:var(--ink)}
.frp-ed{font-variant-ligatures:none;font-feature-settings:"liga" 0,"calt" 0;width:100%;min-height:150px;resize:vertical;font:15px/1.55 "JetBrains Mono",ui-monospace,Menlo,monospace;padding:12px 14px;border-radius:12px;border:1px solid var(--line);background:var(--pan);color:var(--ink);tab-size:2}
.frp-out{border:1px solid var(--line);border-radius:12px;background:var(--card);min-height:64px}
.frp-msg{padding:12px 14px;font-size:15px}
.frp-msg.err{color:var(--bad)}
.frp-msg.err code{font-family:"JetBrains Mono",monospace;font-size:13px;display:block;margin-bottom:4px;overflow-wrap:anywhere}
.frp-msg.ok{font-weight:600}
.frp-tw{overflow:auto;max-height:360px}
.frp-t{border-collapse:collapse;width:100%;font-size:14px}
.frp-t th{position:sticky;top:0;background:var(--card);text-align:left;font-weight:700;padding:8px 12px;border-bottom:1px solid var(--line2,var(--line));color:var(--mut);white-space:nowrap}
.frp-t td{padding:6px 12px;border-bottom:1px solid var(--line);white-space:nowrap}
.frp-t th.n,.frp-t td.n{text-align:right;font-variant-numeric:tabular-nums}
.frp-t .nul{color:var(--mut);font-style:italic}
.frp-t tr.hi td{background:color-mix(in srgb,var(--acc) 14%,transparent)}
.frp-meta{display:flex;justify-content:space-between;gap:8px;padding:6px 12px;font-size:13px;color:var(--mut);border-top:1px solid var(--line)}
.frp-ck{padding:10px 14px;font-weight:700;border-top:1px solid var(--line)}
.frp-ck.yes{color:var(--ink);background:color-mix(in srgb,var(--acc) 16%,transparent)}
.frp-ck.no{color:var(--bad)}
.frq{display:grid;gap:14px}
.frq-c{border:1px solid var(--line);border-radius:12px;padding:14px 16px;background:var(--card)}
.frq-q{margin:0 0 10px}
.frq-code{font-variant-ligatures:none;margin:0 0 10px;padding:10px 12px;border-radius:8px;background:var(--pan);font:14px/1.5 "JetBrains Mono",monospace;overflow-x:auto;white-space:pre}
.frq-o{display:flex;flex-wrap:wrap;gap:8px}
.frq-b{min-height:44px;padding:6px 14px;border-radius:10px;border:1px solid var(--line2);background:var(--bg);color:var(--ink);font:500 15px "Inter",system-ui,sans-serif;cursor:pointer;text-align:left}
.frq-b:hover:not(:disabled){border-color:var(--mut)}
.frq-b:disabled{cursor:default}
.frq-b.right{border-color:var(--acc);background:color-mix(in srgb,var(--acc) 26%,var(--card));font-weight:600}
.frq-b.wrong{border-color:var(--bad);color:var(--bad)}
.frq-w{margin:10px 0 0;font-size:15px}
.frq-w.ok{color:var(--ink)}
.frq-w.no{color:var(--ink)}
.frq-s{margin:0;font-weight:600;display:flex;gap:12px;align-items:center}
.frx{display:grid;gap:12px}
.frx-list{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
.frx-n{width:40px;height:40px;border-radius:50%;border:1px solid var(--line2);background:var(--card);color:var(--ink);font:600 15px "Inter",system-ui,sans-serif;cursor:pointer}
.frx-n.on{border-color:var(--acc);box-shadow:0 0 0 3px color-mix(in srgb,var(--acc) 35%,transparent)}
.frx-n.ok{background:color-mix(in srgb,var(--acc) 35%,var(--card));border-color:var(--acc)}
.frx-n:focus-visible{outline:2px solid var(--acc-ink,var(--ink));outline-offset:2px}
.frx-p{font-size:14px;color:var(--mut);margin-left:6px}
.frx-task{background:var(--pan);border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.frx-q{margin:0 0 8px}
.frx-s{color:var(--mut);font-size:14px}
.frx-act{display:flex;flex-wrap:wrap;gap:8px}
.frx-hint{margin:8px 0 0;color:var(--mut);font-size:15px}
.frn{display:grid;grid-template-columns:minmax(0,1fr) auto minmax(0,1fr);gap:12px;align-items:center}
.frn-a{display:block;padding:12px 14px;border:1px solid var(--line2);border-radius:12px;background:var(--card);color:var(--ink);text-decoration:none;font-weight:600}
.frn-a:last-child{text-align:right}
.frn-a small{display:block;font-weight:500;color:var(--mut);font-size:13px}
.frn-a.off{opacity:.55}
a.frn-a:hover{border-color:var(--acc)}
.frn-pg{color:var(--ink);font-weight:600;font-size:15px}
.frn-mid{display:flex;flex-direction:column;align-items:center;gap:6px;text-align:center}
@media(max-width:600px){.frn{grid-template-columns:minmax(0,1fr)}.frn-a:last-child{text-align:left}.frn-mid{order:3;flex-direction:row;justify-content:center;gap:18px}}
`;document.head.appendChild(s)};
const table=(set,hi)=>{
  const shown=set.values.slice(0,200);
  const num=set.columns.map((c,i)=>shown.length&&shown.every(r=>r[i]===null||typeof r[i]==='number')&&shown.some(r=>typeof r[i]==='number'));
  return `<div class=frp-tw><table class=frp-t><thead><tr>${set.columns.map((c,i)=>`<th${num[i]?' class=n':''}>${esc(c)}</th>`).join('')}</tr></thead><tbody>${shown.map(r=>`<tr${hi&&hi(r,set.columns)?' class=hi':''}>${r.map((v,i)=>v===null?`<td class="nul${num[i]?' n':''}">NULL</td>`:typeof v==='number'?`<td class=n>${esc(Math.round(v*100)/100)}</td>`:`<td>${esc(v)}</td>`).join('')}</tr>`).join('')}</tbody></table></div><div class=frp-meta><span>${set.values.length} row${set.values.length===1?'':'s'}${set.values.length>200?', first 200 shown':''}</span><span>{ms}</span></div>`;
};
const mount=(el,o={})=>{
  css();
  const key='frp-'+(o.id||el.id||'x');
  let saved=null;try{saved=localStorage.getItem(key)}catch(e){}
  el.classList.add('frp');
  el.innerHTML=`${o.examples?`<div class=frp-ex>${o.examples.map((x,i)=>`<button type=button data-i="${i}">${esc(x.label)}</button>`).join('')}</div>`:''}
  <textarea class=frp-ed spellcheck=false autocapitalize=off autocomplete=off aria-label="SQL editor" rows="${o.rows||6}"></textarea>
  <div class=frp-top><button type=button class="frp-b run">Run query</button><span class=frp-st>Ctrl or ⌘ + Enter</span><span class=sp></span>${o.noReset?'':'<button type=button class="frp-b frp-rs">Reset data</button>'}</div>
  <div class=frp-out aria-live=polite><div class=frp-msg>Loading the SQL engine…</div></div>`;
  const ed=el.querySelector('.frp-ed'),out=el.querySelector('.frp-out'),run=el.querySelector('.run');
  ed.value=(o.keep!==false&&saved)||o.sql||'SELECT * FROM orders;';
  const api={el,ed,challenge:o.challenge||null};
  const go=()=>{
    if(!db){out.innerHTML='<div class=frp-msg>Still loading the SQL engine…</div>';return}
    const q=ed.value.trim();if(!q)return;
    const b=bare(q);if(!b){out.innerHTML='<div class=frp-msg>Nothing to run yet. Write a query below the comment lines, then press Run.</div>';return}
    try{localStorage.setItem(key,ed.value)}catch(e){}
    try{
      const r=exec(q),ms=r.ms<1?'under 1 ms':Math.round(r.ms)+' ms';
      let h='';
      if(r.sets.length)h=r.sets.slice(-3).map(s=>table(s,o.highlight).replace('{ms}',ms)).join('');
      else if(r.changed)h=`<div class="frp-msg ok">Done. ${r.changed} row${r.changed===1?'':'s'} changed. <span class=frp-st>${ms}</span></div>`;
      else if(/^(select|with|values|explain|pragma)\b/i.test(b)&&!/\b(insert|update|delete)\b/i.test(b))h=`<div class="frp-msg ok">0 rows returned. The query ran, but no row matched. <span class=frp-st>${ms}</span></div>`;
      else if(/^(insert|update|delete|replace)\b/i.test(b)||/\b(insert|update|delete)\b/i.test(b))h=`<div class="frp-msg ok">Done. 0 rows changed. <span class=frp-st>${ms}</span></div>`;
      else h=`<div class="frp-msg ok">Done. <span class=frp-st>${ms}</span></div>`;
      if(api.challenge){
        const ref=db.exec(api.challenge.sol)[0];const ok=sameResult(r.sets[r.sets.length-1],ref,api.challenge.ordered);
        h+=`<div class="frp-ck ${ok?'yes':'no'}">${ok?'Correct. Your result matches the expected answer.':`Not yet. Expected ${ref?ref.values.length:0} row${ref&&ref.values.length===1?'':'s'}${ref?' with '+ref.columns.length+' column'+(ref.columns.length===1?'':'s'):''}; you returned ${r.sets.length?r.sets[r.sets.length-1].values.length:0}.`}</div>`;
        if(ok&&o.onSolve)o.onSolve(api.challenge);
      }
      out.innerHTML=h;
      if(r.changed&&!r.sets.length)listeners.forEach(f=>f('change'));
    }catch(e){
      const m=String(e.message||e),hint=HINTS.find(([re])=>re.test(m));
      out.innerHTML=`<div class="frp-msg err"><code>${esc(m)}</code>${hint?hint[1](m.match(hint[0]),bare(q)):'Read the message: it names the problem.'}</div>`;
    }
  };
  api.run=go;api.set=(q,runNow)=>{ed.value=q;if(runNow)go()};
  run.onclick=go;
  ed.addEventListener('keydown',e=>{
    if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();go()}
    if(e.key==='Tab'&&!e.shiftKey){e.preventDefault();const s=ed.selectionStart;ed.setRangeText('  ',s,ed.selectionEnd,'end')}
  });
  if(o.examples)el.querySelector('.frp-ex').addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b){ed.value=o.examples[+b.dataset.i].sql;go()}});
  const rs=el.querySelector('.frp-rs');if(rs)rs.onclick=()=>{if(!SQL)return;fresh();out.innerHTML=`<div class="frp-msg ok">Data reset. Every table is back to how this page started.</div>`};
  load().then(()=>{if(o.autorun!==false)go();else out.innerHTML='<div class=frp-msg>Ready. Press Run query.</div>'}).catch(e=>{out.innerHTML=`<div class="frp-msg err">${esc(e.message)}</div>`});
  return api;
};

/* ---------- practice set: numbered tasks checked against a reference answer ---------- */
const practice=(el,o)=>{
  css();
  const key='frx-'+o.id,tasks=o.tasks;let done=new Set();
  try{done=new Set(JSON.parse(localStorage.getItem(key)||'[]'))}catch(e){}
  el.classList.add('frx');
  el.innerHTML=`<div class=frx-list role=list></div><div class=frx-task aria-live=polite></div><div class=frx-ed></div>`;
  const list=el.querySelector('.frx-list'),box=el.querySelector('.frx-task');
  let cur=0;
  const api=mount(el.querySelector('.frx-ed'),{id:'frx-'+o.id,rows:o.rows||5,keep:false,autorun:false,sql:'',onSolve:c=>{if(!done.has(c.i)){done.add(c.i);try{localStorage.setItem(key,JSON.stringify([...done]))}catch(e){}draw()}}});
  const draw=()=>{
    list.innerHTML=tasks.map((t,i)=>`<button type=button role=listitem class="frx-n${done.has(i)?' ok':''}${i===cur?' on':''}" data-i="${i}" aria-label="Task ${i+1}${done.has(i)?', solved':''}">${done.has(i)?'✓':i+1}</button>`).join('')+`<span class=frx-p>${done.size} of ${tasks.length} solved</span>`;
  };
  const open=i=>{
    cur=i;const t=tasks[i];
    api.challenge={i,sol:t.sol,ordered:!!t.ordered};
    box.innerHTML=`<p class=frx-q><b>Task ${i+1}.</b> ${esc(t.q)}${t.ordered?' <span class=frx-s>Row order matters.</span>':''}</p><div class=frx-act><button type=button class="frp-b frx-h">Hint</button><button type=button class="frp-b frx-a">Show answer</button>${i<tasks.length-1?'<button type=button class="frp-b frx-nx">Next task</button>':''}</div><p class=frx-hint hidden>${esc(t.h||'Look back at the examples above.')}</p>`;
    box.querySelector('.frx-h').onclick=()=>{box.querySelector('.frx-hint').hidden=false};
    box.querySelector('.frx-a').onclick=()=>api.set('-- One correct answer (others exist)\n'+t.sol,true);
    const nx=box.querySelector('.frx-nx');if(nx)nx.onclick=()=>open(i+1);
    api.set(`-- Task ${i+1}: write your query below, then press Run query\n`,false);
    draw();
  };
  list.addEventListener('click',e=>{const b=e.target.closest('[data-i]');if(b)open(+b.dataset.i)});
  open(0);
  return api;
};

/* ---------- quick check: multiple-choice questions with explanations ---------- */
const quiz=(el,o)=>{
  css();
  const qs=o.qs,got={};
  el.classList.add('frq');
  const draw=()=>{
    const ks=Object.keys(got).filter(k=>/^\d+$/.test(k)),right=ks.filter(k=>got[k]).length,ans=ks.length;
    el.innerHTML=qs.map((q,i)=>`<div class=frq-c><p class=frq-q><b>${i+1}.</b> ${q.html?q.q:esc(q.q)}</p>${q.code?`<pre class=frq-code>${esc(q.code)}</pre>`:''}<div class=frq-o>${q.opts.map((t,j)=>{const st=i in got?(j===q.a?' right':(got[i]===false&&got['p'+i]===j?' wrong':'')):'';return `<button type=button class="frq-b${st}" data-q="${i}" data-o="${j}"${i in got?' disabled':''}>${esc(t)}</button>`}).join('')}</div>${i in got?`<p class="frq-w ${got[i]?'ok':'no'}">${got[i]?'Right.':'Not quite.'} ${q.html?q.why:esc(q.why)}</p>`:''}</div>`).join('')+`<p class=frq-s>${ans?`${right} of ${ans} right`:''}${ans===qs.length?` <button type=button class="frp-b frq-r">Try again</button>`:''}</p>`;
  };
  el.addEventListener('click',e=>{
    const b=e.target.closest('[data-q]');
    if(b){const i=+b.dataset.q,j=+b.dataset.o;got[i]=j===qs[i].a;got['p'+i]=j;draw();return}
    if(e.target.closest('.frq-r')){Object.keys(got).forEach(k=>delete got[k]);draw()}
  });
  draw();
};

/* ---------- lesson list and navigation ---------- */
/* [number, title, cloud artifact URL ('' if not published), local file name] */
const LESSONS=[
  ['01','What a database is','https://claude.ai/artifact/Sz6dHG2pYYApRkR25kS7Ni','01-introduction-to-databases.html'],
  ['02','Set up and meet the data','https://claude.ai/artifact/GZ3XSnc2p17yMb3KB9LPdR','02-setup-and-sample-data.html'],
  ['03','How a SQL query runs','https://claude.ai/artifact/4fi8tQZAkuodNifnXQwYzH','03-query-execution.html'],
  ['04','SELECT, filter and sort','https://claude.ai/artifact/D2dPxU3GpzfgfzhCNSD2pR','04-select-filter-sort.html'],
  ['05','NULL handling','https://claude.ai/artifact/DsC8kv86TGCqxdkMM6REfs','05-null-handling.html'],
  ['06','Aggregations and GROUP BY','https://claude.ai/artifact/67eBw5MWa5NZ8apfVqK9r9','06-aggregations-group-by.html'],
  ['07','String and date functions','https://claude.ai/artifact/DHKG5yHjoaKLZHvNyFMk2H','07-string-date-functions.html'],
  ['08','Joins','https://claude.ai/artifact/HW2DQ4NT26H3vgyvUwViwB','08-joins.html'],
  ['09','Subqueries and CTEs','https://claude.ai/artifact/8M15hFYV54B6YQdsF1567J','09-subqueries-and-ctes.html'],
  ['10','Window functions','https://claude.ai/artifact/XTf8WPQt7U4m7PQg6sLPeh','10-window-functions.html'],
  ['11','Set operations and pivot','https://claude.ai/artifact/MBEBMn2T186hThCCs38V1f','11-set-operations-and-pivot.html'],
  ['12','Creating and changing data','https://claude.ai/artifact/7nQ1TW5ZyX3czy4THVLxrK','12-ddl-dml-merge.html'],
  ['13','Views, transactions and ACID','https://claude.ai/artifact/MjH9shPtXFoLQHhxjNR1QP','13-views-transactions-acid.html'],
  ['14','Indexes and performance','https://claude.ai/artifact/HGKwJWzDpNot1TASEBzgcL','14-indexes-and-performance.html'],
  ['15','SQL interview patterns','https://claude.ai/artifact/3mBUkumsRpMPApR4L9akBz','15-interview-patterns.html'],
  ['16','Exercises and solutions','https://claude.ai/artifact/9HPuZVm6YRNcRReuqNgsL1','16-exercises.html'],
  ['18','Interview questions','https://claude.ai/artifact/B8dN34CoGtPavAwboDXd3H','18-interview-questions.html'],
  ['19','Practice plan and checklist','https://claude.ai/artifact/53LEY3NkEgXwjgAMr59jAa','19-practice-plan.html']
];
const PLAYGROUND=['https://claude.ai/artifact/4cEttfij748suxfCwRRi8d','sql-playground.html'];
const HOME=['https://claude.ai/artifact/4UUkoDdrJF64xT5wLiMqeT','index.html'];
const DBREF=['https://claude.ai/artifact/LiopWRydsoJVaAuofZ8M4p','database-commands.html'];
/* Opened from disk (file://) or a local server: links go to the local .html files. Published: links go to the cloud artifacts. */
const LOCAL=location.protocol==='file:'||/^(localhost|127\.0\.0\.1|\[::1\])$/.test(location.hostname);
const href=(cloud,file)=>LOCAL?file:cloud;
const lessonHref=l=>l?href(l[2],l[3]):'';
/* Rewrite any hard-coded artifact link in the page to its local file when running locally. */
const localizeLinks=root=>{
  if(!LOCAL)return;
  const map={};LESSONS.forEach(l=>{if(l[2])map[l[2]]=l[3]});map[PLAYGROUND[0]]=PLAYGROUND[1];if(HOME[0])map[HOME[0]]=HOME[1];if(DBREF[0])map[DBREF[0]]=DBREF[1];
  (root||document).querySelectorAll('a[href^="https://claude.ai/artifact/"]').forEach(a=>{const k=a.getAttribute('href').split(/[?#]/)[0];if(map[k])a.setAttribute('href',map[k])});
};
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',()=>localizeLinks());else localizeLinks();
addEventListener('load',()=>localizeLinks());
const nav=(el,n)=>{
  css();
  const i=LESSONS.findIndex(l=>l[0]===n),p=i>0?LESSONS[i-1]:null,x=i>=0?LESSONS[i+1]:null;
  const a=(l,dir)=>l?(lessonHref(l)?`<a class=frn-a href="${esc(lessonHref(l))}"><small>${dir}</small>${l[0]} · ${esc(l[1])}</a>`:`<span class="frn-a off"><small>${dir}</small>${l[0]} · ${esc(l[1])} (coming)</span>`):(dir==='Next'?'<span class="frn-a off"><small>Next</small>End of the SQL chapter</span>':'<span></span>');
  const home=href(HOME[0],HOME[1]);
  el.innerHTML=`<nav class=frn aria-label="Lessons">${a(p,'Previous')}<span class=frn-mid>${home?`<a class=frn-pg href="${esc(home)}">All lessons</a>`:''}<a class=frn-pg href="${esc(href(PLAYGROUND[0],PLAYGROUND[1]))}">SQL playground</a></span>${a(x,'Next')}</nav>`;
};

window.FR={T,ORDER,TRICKY,EXTRA,EXTRA_ABOUT,addSetup,practice,quiz,LESSONS,PLAYGROUND,HOME,DBREF,LOCAL,lessonHref,href,localizeLinks,nav,sql,load,query,mount,fresh:()=>SQL&&fresh(),onChange:f=>listeners.add(f),sameResult,esc,
  rowsOf:n=>T[n].rows.map(r=>Object.fromEntries(T[n].cols.map((c,i)=>[c[0],r[i]])))};
})();
