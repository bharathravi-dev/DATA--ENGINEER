# 13: Networking & Remote Access

## What you'll learn
- SSH: connecting, key-based login, `~/.ssh/config`, jump hosts, tunnels
- Copying files: `scp` and `rsync`
- HTTP from the shell: `curl` (APIs, downloads, debugging) and `wget`
- Network troubleshooting: DNS, ports, connectivity (`ping`, `nc`, `dig`, `ss`)
- What you'll do on EMR / Dataproc / edge nodes

> Most commands here need a remote server or the internet, so they're shown in `bash` blocks (not run). A few local `curl` examples use a tiny Python web server.

---

## 1. SSH: secure shell

```bash
ssh asha@10.0.1.25                       # user@host (prompts for a password, or uses keys)
ssh -i ~/.ssh/emr-key.pem hadoop@ec2-…compute.amazonaws.com    # a specific key (AWS EMR primary node)
ssh -p 2222 asha@host                    # a non-default port
ssh asha@host 'df -h /data && tail -n 20 /var/log/etl/ingest.log'   # run a command remotely, then exit
exit                                     # leave (or Ctrl+D)
```

### Key-based login (do this instead of passwords)
```bash
ssh-keygen -t ed25519 -C "asha@laptop"       # creates ~/.ssh/id_ed25519 (PRIVATE: never share it) + id_ed25519.pub (public)
ssh-copy-id asha@10.0.1.25                   # appends your public key to the server's ~/.ssh/authorized_keys
ssh asha@10.0.1.25                           # now logs in without a password
chmod 700 ~/.ssh && chmod 600 ~/.ssh/id_ed25519     # ssh refuses keys with loose permissions (file 07)
```
**How it works:** the server keeps your **public** key. On login it challenges your client to prove it holds the matching **private** key. The private key never leaves your machine.
**Cloud equivalents:** AWS SSM Session Manager and Azure Bastion give shell access without opening port 22 or managing keys. Many companies prefer them.

### ~/.ssh/config: name your servers
```text
Host emr-dev
    HostName ec2-1-2-3-4.ap-south-1.compute.amazonaws.com
    User hadoop
    IdentityFile ~/.ssh/emr-key.pem

Host airflow-prod
    HostName 10.0.5.20
    User etl
    ProxyJump bastion            # hop through a bastion/jump host

Host bastion
    HostName bastion.company.com
    User asha
```
Then just type `ssh emr-dev` or `scp file airflow-prod:/tmp/`.

### Tunnels (port forwarding)
Reach a web UI that's only reachable from inside the network:
```bash
ssh -L 8080:localhost:8080 emr-dev        # open http://localhost:8080 on your laptop → port 8080 on the server
ssh -L 18080:localhost:18080 emr-dev      # Spark History Server
ssh -L 5432:db.internal:5432 bastion      # reach a private database through a bastion
ssh -N -f -L 8888:localhost:8888 host     # -N: no remote shell, -f: go to the background
```

---

## 2. Copying files: scp & rsync

```bash
scp report.csv emr-dev:/tmp/                     # local → remote
scp emr-dev:/var/log/spark/app.log ./logs/       # remote → local
scp -r ./dags airflow-prod:/opt/airflow/         # a directory
```
**rsync** is better for anything big or repeated: it only transfers what changed, can resume, and checks the result.
```bash
rsync -avz ./dags/ airflow-prod:/opt/airflow/dags/          # -a archive (keeps permissions/times), -v verbose, -z compress
rsync -avz --delete ./dags/ airflow-prod:/opt/airflow/dags/ # make the destination an exact mirror (⚠️ deletes extra files)
rsync -avz --dry-run --delete src/ dst/                     # ALWAYS preview --delete first
rsync -av --partial --progress big.parquet host:/data/      # resumable, shows progress
```
⚠️ **Trailing slash:** `rsync src/ dst/` copies the **contents** of src into dst; `rsync src dst/` creates `dst/src/`.

`rsync` works locally too (copying between folders), which makes it a safer `cp -r` with progress and resume:
```console
$ mkdir -p r_demo && rsync -a practice-data/landing/ r_demo/landing_copy/ && ls r_demo/landing_copy | wc -l
5
$ rsync -a practice-data/landing/ r_demo/landing_copy/ && echo "second run copies nothing new"
second run copies nothing new
$ rm -r r_demo
```

---

## 3. curl: HTTP from the command line

```bash
curl https://api.example.com/v1/orders                                # GET; prints the body
curl -s -o orders.json https://api.example.com/v1/orders              # -s silent, -o save to a file
curl -sS --fail -H "Authorization: Bearer $TOKEN" "https://api.example.com/v1/orders?page=2" | jq '.data | length'
curl -X POST -H "Content-Type: application/json" -d '{"status":"SHIPPED"}' https://api.example.com/v1/orders/7
curl -I https://example.com                                           # headers only (status, content-type…)
curl -w '%{http_code} %{time_total}s\n' -o /dev/null -s https://example.com    # status code + timing
curl --retry 5 --retry-delay 2 --max-time 60 -O https://data.example.com/big.csv.gz   # resilient download
```
| Option | Meaning |
|---|---|
| `-s` / `-sS` | Silent (no progress bar) / silent but still show errors |
| `--fail` (`-f`) | **Exit non-zero on HTTP 4xx/5xx** (otherwise curl exits 0 even on a 500!) |
| `-o file` / `-O` | Save to a file / save under the remote name |
| `-H "K: V"` | A header (auth, content type) |
| `-d data` / `--data-binary @file` | A request body |
| `-X METHOD` | GET/POST/PUT/DELETE |
| `-L` | Follow redirects |
| `--retry N`, `--max-time S`, `--connect-timeout S` | Resilience and timeouts |
| `-u user:pass` | Basic auth (avoid putting it on the command line: it shows up in shell history and `ps`) |

A local demo, using Python's built-in web server to serve the practice data:
```console
$ (cd practice-data && python3 -m http.server 8765 >/dev/null 2>&1 &) ; sleep 1
$ curl -s http://localhost:8765/products.csv | head -2
product_id,product_name,category,price
1,Laptop,Electronics,60000
$ curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8765/missing.csv
404
$ curl -s --fail http://localhost:8765/missing.csv > /dev/null; echo "exit=$?"
exit=22
$ curl -s http://localhost:8765/customers.json | jq -r '.[0].name'
Anil
$ pkill -f "http.server 8765"
```
(curl exits with **22** when `--fail` sees an HTTP error. Without `--fail` it would exit 0, and your script would happily save an error page as "data".)

`wget` is similar (`wget -q -O out.csv URL`, `wget -c` to resume), and it's often available on minimal servers where curl isn't, or the other way round.

---

## 4. Network troubleshooting

"The job can't connect to the database / API / Kafka." Work through the layers:
```bash
# 1. DNS: does the name resolve?
nslookup db.internal.company.com        # or: dig +short db.internal.company.com / host db.internal…
# 2. Is the host reachable? (many cloud networks block ping, so don't over-trust it)
ping -c 3 10.0.5.20
# 3. Is the PORT open from here? (the most useful test)
nc -zv db.internal.company.com 5432     # "succeeded" / "Connection refused" / it hangs = a firewall
curl -v telnet://kafka-1:9092           # an alternative when nc isn't installed
# 4. What is listening on THIS machine?
ss -tlnp                                # (Linux) listening TCP ports + processes (older: netstat -tlnp)
lsof -i :8080                           # who is using port 8080
# 5. The route / my IP
ip addr        # (Linux) my addresses   |  ifconfig on macOS
traceroute host
curl -s ifconfig.me                     # my public IP (as seen from the internet)
```
| Symptom | Likely cause |
|---|---|
| "Name or service not known" | DNS: a wrong hostname, or private DNS that isn't reachable |
| "Connection refused" | The host is reachable, but nothing is listening on that port (service down, wrong port) |
| A **timeout** / hang | A firewall, security group, NSG or route blocks it, or the host is down |
| "Connection reset" | The service closed the connection (TLS mismatch, limits) |
| TLS / certificate errors | An expired certificate, a corporate proxy, a missing CA bundle |

**Common ports:** 22 SSH · 80/443 HTTP(S) · 5432 PostgreSQL · 3306 MySQL · 1433 SQL Server · 1521 Oracle · 9092 Kafka · 2181 ZooKeeper · 6379 Redis · 9042 Cassandra · 27017 MongoDB · 8080 Airflow / Spark master UI · 4040 Spark app UI · 18080 Spark History · 8088 YARN · 9870 HDFS NameNode.

---

## 5. On a Spark / Hadoop edge node (EMR, Dataproc)

```bash
ssh emr-dev
hdfs dfs -ls /user/hadoop/                    # HDFS has its own ls/cp/mkdir/rm commands
hdfs dfs -put local.csv /data/landing/
hdfs dfs -du -h /data
yarn application -list                        # running Spark/YARN apps
yarn logs -applicationId application_1700000000000_0042 | less     # the logs of a finished app
spark-submit --master yarn --deploy-mode cluster --num-executors 4 job.py --run-date 2026-03-01
aws s3 ls s3://my-bucket/landing/             # on EMR, the instance role gives S3 access (file 15)
```

---

## Common mistakes
1. Private keys with loose permissions, or private keys copied to servers or shared
2. Passwords or tokens on the command line (they end up in history and `ps`)
3. `curl` without `--fail` in scripts (HTTP errors look like success)
4. No timeouts on network calls in scripts
5. `rsync --delete` without `--dry-run` first
6. Trusting `ping` failures (ICMP is often blocked) instead of testing the actual port

## Interview questions
1. How does SSH key authentication work? Which key goes where?
2. `scp` vs `rsync`?
3. How do you access a web UI on a private cluster from your laptop? *(An SSH tunnel: `ssh -L`.)*
4. A pipeline can't connect to a database. How do you troubleshoot it?
5. "Connection refused" vs a timeout: what does each tell you?
6. Why use `curl --fail` in scripts?
7. Name the default ports of a few databases and Spark UIs.

## Try it yourself (answers in [19-solutions.md](19-solutions.md#13-networking-and-remote))
1. Generate an ed25519 key pair (in a temp folder) and look at both files. Which one would you put on a server?
2. Write an `~/.ssh/config` entry named `dataproc-dev` for user `asha`, host `34.1.2.3`, key `~/.ssh/gcp_key`.
3. Serve `practice-data/` with `python3 -m http.server`, download `orders.csv` with curl, and count its rows.
4. Write a command that prints only the HTTP status code of a URL.
5. Which command checks whether port 5432 on `db.internal` is reachable from your machine?

**Next:** [14-archives-compression-disk.md](14-archives-compression-disk.md)
