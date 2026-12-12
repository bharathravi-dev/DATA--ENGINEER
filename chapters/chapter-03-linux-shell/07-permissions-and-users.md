# 07: Permissions & Users

## What you'll learn
- Users, groups and the root user; `whoami`, `id`
- Reading permission strings like `-rwxr-x---`
- `chmod` in symbolic (`u+x`) and numeric (`755`) forms
- `chown` / `chgrp`, `umask`
- `sudo` and the principle of least privilege
- Permissions you'll hit in data engineering: scripts, SSH keys, shared folders, service accounts

---

## 1. Users & groups

- Every file has an **owner (user)** and a **group**.
- Every process runs **as a user**, and can only do what that user is allowed to do.
- **root** (user id 0) can do anything. Avoid working as root.
- Services often run as dedicated users (`airflow`, `spark`, `hdfs`, `kafka`), so a bug in one service can't damage others.

```console
$ whoami
...
$ id -un
...
```
```bash
id                  # uid=1001(asha) gid=1001(asha) groups=1001(asha),27(sudo),999(docker)
groups              # the groups you belong to
sudo useradd -m -s /bin/bash etl_user          # create a user (Linux)
sudo usermod -aG docker asha                   # add a user to a group (log out and in again to apply)
```

---

## 2. Reading permissions

```
-rwxr-x---  1 asha  data_eng  2048 Mar  1 10:15 ingest.sh
│└┬┘└┬┘└┬┘     │     │
│ │  │  │      │     └ group
│ │  │  │      └ owner
│ │  │  └ OTHERS: ---  (no access)
│ │  └ GROUP:  r-x  (read + execute)
│ └ OWNER (user): rwx  (read + write + execute)
└ type: - file, d directory, l symlink
```
| Letter | On a file | On a directory |
|---|---|---|
| `r` (read) | Read the contents | List the names (`ls`) |
| `w` (write) | Modify the contents | Create, delete and rename files **inside** it |
| `x` (execute) | Run it as a program/script | Enter it (`cd`) and access files inside |

⚠️ **Deleting a file depends on the directory's `w` permission**, not the file's.
⚠️ A directory needs `x` before you can `cd` into it or open anything inside it, even if you know the file's name.

---

## 3. chmod: change permissions

### Numeric (octal): r = 4, w = 2, x = 1, added up per group
| Number | Permissions | Typical use |
|---|---|---|
| `7` | rwx | |
| `6` | rw- | |
| `5` | r-x | |
| `4` | r-- | |
| `0` | --- | |

| Mode | Meaning | Use for |
|---|---|---|
| **`755`** | rwxr-xr-x | Scripts and programs; public directories |
| **`644`** | rw-r--r-- | Normal files (configs, data) |
| **`600`** | rw------- | **Secrets: SSH private keys, `.env`, credential files** |
| `700` | rwx------ | Private directories (`~/.ssh`) |
| `750` / `640` | Owner full, group read, others nothing | Shared team folders |
| `777` | Everyone can do everything | ⚠️ Almost never right ("it fixed the error" isn't a reason) |

```console
$ mkdir -p perm_demo && printf '#!/usr/bin/env bash\necho "hello from script"\n' > perm_demo/hello.sh
$ ./perm_demo/hello.sh
...Permission denied
$ chmod 755 perm_demo/hello.sh
$ ./perm_demo/hello.sh
hello from script
$ ls -l perm_demo/hello.sh | cut -c1-10
-rwxr-xr-x
$ chmod 600 perm_demo/hello.sh && ls -l perm_demo/hello.sh | cut -c1-10
-rw-------
$ chmod u+x,g+r perm_demo/hello.sh && ls -l perm_demo/hello.sh | cut -c1-10
-rwxr-----
$ rm -r perm_demo
```

### Symbolic
| Example | Meaning |
|---|---|
| `chmod +x script.sh` | Add execute for everyone (as umask allows) |
| `chmod u+x` | Add execute for the owner (u = user) |
| `chmod g+w` | Add write for the group |
| `chmod o-rwx` | Remove all access for others |
| `chmod a+r` | Add read for all |
| `chmod -R g+rX dir` | Recursive; capital `X` = execute only on directories (and already-executable files) |

### "Permission denied" when running a script: the checklist
1. Is it executable? → `chmod +x script.sh`
2. Is the shebang right? → the first line is `#!/usr/bin/env bash`
3. Is the filesystem mounted `noexec` (sometimes `/tmp`)? → run it with `bash script.sh`
4. Can you `x` every parent directory?

---

## 4. Ownership: chown, chgrp

```bash
sudo chown airflow:airflow /opt/airflow/dags/etl.py      # owner:group
sudo chown -R spark:data_eng /data/shared                 # recursive
chgrp data_eng report.csv                                 # change the group only (if you're a member)
```
Common data engineering issue: a job that runs as `airflow` can't read files created by `asha`. Fix it with a shared group plus group permissions (`chmod 750`, `g+s` on the directory), not with `777`.

**setgid on directories:** `chmod g+s /data/shared` makes new files inherit the directory's group. That's ideal for team folders.

---

## 5. umask: default permissions for new files

```console
$ umask
...
```
`umask 022` (the usual default) → new files are `644` and new directories `755`. `umask 027` → `640` / `750` (no access for others). Services handling sensitive data often set a stricter umask.

---

## 6. sudo & least privilege

```bash
sudo systemctl restart airflow-scheduler     # run ONE command as root
sudo -u airflow airflow dags list            # run as another user
sudo -i                                      # a root shell (avoid; easy to break things)
```
- `sudo` asks for **your** password and logs the command, which gives an audit trail.
- **Principle of least privilege:** grant only the access that's needed. The same idea runs through cloud IAM roles, Unity Catalog grants and database GRANTs (Chapter 1, file 12).
- Never run pipelines as root. Use a service user.

---

## 7. Permissions in data engineering

| Situation | Correct permissions |
|---|---|
| SSH private key `~/.ssh/id_ed25519` | `600` (ssh **refuses** keys that are too open: "UNPROTECTED PRIVATE KEY FILE!") |
| `~/.ssh` directory | `700` |
| `.env`, `credentials.json`, `~/.aws/credentials`, `~/.databrickscfg` | `600` |
| Shell scripts | `755` (or `750`) |
| Shared data folder for a team | Owned by the team group, `2770` / `2750` (setgid + group access) |
| Cron and Airflow DAG files | Readable by the service user |

**Cloud storage (S3, ADLS, GCS) doesn't use Linux permissions.** Access there is controlled by IAM roles, policies and ACLs (Chapter 11 of the syllabus).

---

## Common mistakes
1. `chmod 777` to "fix" errors (a security hole)
2. Private keys or credential files readable by others
3. Running services or pipelines as root
4. Forgetting that deleting a file depends on the directory's permissions
5. `chmod -R 755` on data files (makes them executable; use `X` or separate files from dirs)
6. Files created by one user unreadable by the service user (use shared groups)

## Interview questions
1. What does `chmod 755` mean? `644`? `600`?
2. What's the difference between `r`, `w` and `x` on a directory?
3. How do you make a script executable?
4. What is `sudo`? Why shouldn't you run everything as root?
5. How do you change a file's owner?
6. What permissions should an SSH private key have?
7. What is umask?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#07-permissions-and-users))
1. Convert to numbers: `rwxr-x---`, `rw-rw-r--`, `r--------`.
2. Convert to letters: `750`, `640`, `711`.
3. Create a script that prints today's date. Make it executable for you only, and run it.
4. Why might `cat /data/team/report.csv` fail with "Permission denied" even when the file is `644`?
5. Which command would you run to give the group `data_eng` read access to a directory tree, without making the files executable?

**Next:** [08-processes-and-jobs.md](08-processes-and-jobs.md)
