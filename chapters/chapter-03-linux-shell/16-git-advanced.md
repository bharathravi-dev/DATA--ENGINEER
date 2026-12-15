# 16: Git: From Basics to Advanced ⭐

> The course covers Git basics in Phase 3. This file goes further: **how professional teams use Git**, which is exactly what interviewers probe ("merge vs rebase?", "how do you undo a pushed commit?", "describe your branching strategy").
> The examples create a throwaway repository called `git-demo/` inside the chapter folder. Commit hashes differ on every machine, so they're shown as `...`.

## What you'll learn
- Git's model: working tree → staging area → commits → branches → remotes
- The daily workflow: status, add, commit, log, diff
- Branches, **merge vs rebase**, resolving conflicts
- Undoing things: restore, reset (soft/mixed/hard), revert, reflog
- stash, cherry-pick, tags
- `.gitignore`, and keeping secrets out of Git
- Pull requests, code review, branching strategies, commit-message conventions
- Git for data engineering repos (what to commit, what not to)

---

## 1. The mental model

```
 working tree  ──git add──►  staging area (index)  ──git commit──►  local repository  ──git push──►  remote (GitHub/Azure Repos/GitLab)
 (your files)                (what goes in the next commit)          (history of commits)              ◄──git pull / fetch──
```
- A **commit** is a snapshot of the whole project, plus its author, a message and a pointer to its parent commit(s). It's identified by a hash (`a1b2c3d…`).
- A **branch** is just a movable pointer to a commit. `HEAD` is "where you are now".
- **Remote** branches (`origin/main`) are your local copy of what the server had at your last `fetch`.

---

## 2. Daily workflow

```console
$ mkdir git-demo && cd git-demo
$ git init -q -b main
$ git config user.name "Asha" && git config user.email "asha@example.com"
$ printf 'order_id,amount\n1,60800\n' > orders.csv
$ git status --short
?? orders.csv
$ git add orders.csv
$ git status --short
A  orders.csv
$ git commit -q -m "Add orders sample file"
$ git log --oneline
... Add orders sample file
$ printf '2,800\n' >> orders.csv
$ git diff --stat
 orders.csv | 1 +
 1 file changed, 1 insertion(+)
$ git commit -q -am "Add order 2"
$ git log --oneline | wc -l
2
```
| Command | Does |
|---|---|
| `git status` (`-s` short) | What's changed, staged or untracked (`??` untracked, `A` added, `M` modified) |
| `git add file` / `git add -p` | Stage a file / stage **chosen hunks** interactively (great for clean commits) |
| `git commit -m "msg"` | Commit the staged changes (`-a` also stages tracked, modified files) |
| `git diff` / `git diff --staged` | Unstaged / staged changes |
| `git log --oneline --graph --all` | A compact history of all branches |
| `git log -p file` / `git blame file` | The history of a file / who last changed each line |
| `git show <hash>` | One commit's details and diff |

---

## 3. Branches

```console
$ git switch -q -c feature/add-status
$ printf 'order_id,amount,status\n1,60800,DELIVERED\n2,800,DELIVERED\n' > orders.csv
$ git commit -q -am "Add status column"
$ git branch
* feature/add-status
  main
$ git switch -q main
$ head -1 orders.csv
order_id,amount
$ git merge -q feature/add-status
$ head -1 orders.csv
order_id,amount,status
$ git branch -d feature/add-status
Deleted branch feature/add-status (was ...).
```
| Command | Does |
|---|---|
| `git switch -c name` | Create and switch to a branch (older: `git checkout -b name`) |
| `git switch name` | Switch branches |
| `git branch` / `-a` / `-vv` | List local / all / with tracking info |
| `git branch -d name` / `-D` | Delete a merged branch / force delete |
| `git push -u origin name` | Publish the branch and set its upstream |

That merge was a **fast-forward**: main simply moved its pointer forward, because main had no new commits of its own.

---

## 4. ⭐ Merge vs rebase

When both branches have new commits:
```
main:     A───B───C           feature:  A───B───D───E
```
**Merge** (`git switch main && git merge feature`) creates a **merge commit** M that joins the histories:
```
A───B───C───────M
         \     /
          D───E
```
- ✅ Keeps the true history; safe for shared branches
- ❌ The history gets noisy with many merge commits

**Rebase** (`git switch feature && git rebase main`) **replays** feature's commits on top of main, creating **new** commits D′ and E′:
```
A───B───C───D′───E′
```
- ✅ A clean, linear history
- ❌ It **rewrites** commits (new hashes), so **never rebase commits that others have already pulled**

Let's see a rebase:
```console
$ git switch -q -c feature/add-channel
$ printf 'notes: channel column planned\n' > NOTES.md && git add NOTES.md && git commit -q -m "Add notes"
$ git switch -q main
$ printf '3,12000,SHIPPED\n' >> orders.csv && git commit -q -am "Add order 3"
$ git switch -q feature/add-channel
$ git rebase -q main
$ git log --oneline | head -3
... Add notes
... Add order 3
... Add status column
$ git switch -q main && git merge -q --ff-only feature/add-channel && git log --oneline | wc -l
5
```
The history is now linear: "Add notes" sits on top of "Add order 3".

| Rule of thumb | |
|---|---|
| Updating **your own** feature branch with the latest main | `git rebase main` (or `git pull --rebase`) |
| Integrating a finished feature into main | A merge via a **Pull Request** (often "squash merge") |
| Shared/public branches (main, release) | **Never rewrite** them (no rebase, no force-push) |
| Cleaning up your own commits before a PR | Interactive rebase: `git rebase -i HEAD~3` (squash, reword, reorder) |

**Squash merge:** all of a PR's commits become **one** commit on main. A popular default, because it keeps main's history readable.

---

## 5. Resolving merge conflicts

A conflict happens when two branches change **the same lines**:
```console
$ printf 'env=dev\nbatch_size=1000\n' > config.txt && git add config.txt && git commit -q -m "Add config"
$ git switch -q -c tune-batch && sed 's/1000/5000/' config.txt > c.tmp && mv c.tmp config.txt && git commit -q -am "Batch 5000"
$ git switch -q main && sed 's/1000/2000/' config.txt > c.tmp && mv c.tmp config.txt && git commit -q -am "Batch 2000"
$ git merge tune-batch
Auto-merging config.txt
CONFLICT (content): Merge conflict in config.txt
Automatic merge failed; fix conflicts and then commit the result.
$ cat config.txt
env=dev
<<<<<<< HEAD
batch_size=2000
=======
batch_size=5000
>>>>>>> tune-batch
$ printf 'env=dev\nbatch_size=5000\n' > config.txt
$ git add config.txt && git commit -q --no-edit
$ git log --oneline -1
... Merge branch 'tune-batch'
```
**How to resolve one:**
1. `git status` lists the conflicted files.
2. Open each one. Between `<<<<<<< HEAD` (your side) and `=======` is the current branch's version; between `=======` and `>>>>>>> branch` is the incoming version.
3. Edit the file to the correct final content and **delete the markers**. (VS Code shows buttons: "Accept Current / Incoming / Both".)
4. `git add` the file, then `git commit` (for a merge) or `git rebase --continue` (for a rebase).
5. Want to give up? `git merge --abort` / `git rebase --abort` returns you to where you started.

**Fewer conflicts:** small PRs, merging main into your branch (or rebasing) often, and agreed formatting (auto-formatters such as ruff and black).

---

## 6. Undoing things ⭐

| Situation | Command |
|---|---|
| Discard uncommitted changes to a file | `git restore file` |
| Unstage a file (keep the changes) | `git restore --staged file` |
| Fix the last commit's message or add a forgotten file (**not pushed yet**) | `git commit --amend` |
| Undo the last commit, **keeping the changes staged** | `git reset --soft HEAD~1` |
| Undo the last commit, keeping the changes unstaged | `git reset HEAD~1` (`--mixed` is the default) |
| Undo the last commit and **throw the changes away** ⚠️ | `git reset --hard HEAD~1` |
| Undo a commit that is **already pushed/shared** | `git revert <hash>` (a new commit that inverts it: history stays intact) |
| "I lost a commit / reset too far!" | `git reflog`, then `git reset --hard <hash>` |

```console
$ printf 'oops\n' >> orders.csv && git commit -q -am "Bad change"
$ git revert --no-edit HEAD > /dev/null
$ git log --oneline -2
... Revert "Bad change"
... Bad change
$ tail -1 orders.csv
3,12000,SHIPPED
$ git reset -q --soft HEAD~1
$ git status --short
M  orders.csv
$ git reset -q --hard HEAD
$ git status --short
```
**reset vs revert:** `reset` moves the branch pointer backwards (it rewrites history, so use it only for local, unpushed commits). `revert` adds a new "undo" commit (safe for shared branches). **For anything on main that's already pushed, use revert.**

---

## 7. stash, cherry-pick, tags

```console
$ printf 'work in progress\n' >> NOTES.md
$ git stash -q
$ git status --short
$ git stash list | wc -l
1
$ git stash pop -q
$ git status --short
 M NOTES.md
$ git restore NOTES.md
```
| Command | Use |
|---|---|
| `git stash` / `git stash pop` | Park unfinished work, switch branches to fix something urgent, then bring the work back |
| `git stash -u` | Include untracked files |
| `git cherry-pick <hash>` | Copy one specific commit onto the current branch (e.g. a hotfix from main to a release branch) |
| `git tag -a v1.2.0 -m "Release 1.2.0"` + `git push origin v1.2.0` | Mark releases (deployments are often triggered by tags) |

---

## 8. .gitignore & secrets

```console
$ printf '.env\n__pycache__/\n*.log\noutput/\n.venv/\n' > .gitignore
$ printf 'API_TOKEN=secret\n' > .env && touch run.log
$ git status --short
?? .gitignore
$ git check-ignore -v .env
.gitignore:1:.env	.env
```
**A typical data engineering `.gitignore`:**
```text
.venv/  __pycache__/  *.pyc  .pytest_cache/  .ipynb_checkpoints/
.env  *.pem  *.key  credentials.json  .databrickscfg
output/  data/  *.parquet  *.csv.gz  spark-warehouse/  metastore_db/  derby.log
.DS_Store  .idea/  .vscode/  *.log
```
⚠️ **If a secret is committed, deleting the file later doesn't remove it from history.** Rotate the secret immediately, then clean the history (`git filter-repo`) if you need to. Prevent it in the first place with pre-commit hooks (gitleaks, detect-secrets) and GitHub secret scanning.

**Don't commit data files** (CSV/Parquet extracts, large binaries): they bloat the repo forever. Keep data in the lake; put small test fixtures under `tests/fixtures/`. Use Git LFS if you really need large files.

---

## 9. Working with remotes & Pull Requests

```bash
git clone git@github.com:company/data-pipelines.git
git remote -v                         # where origin points
git fetch origin                      # download new commits (doesn't change your files)
git pull --rebase origin main         # fetch + rebase your local commits on top
git push -u origin feature/orders-scd2
git push --force-with-lease           # after rebasing YOUR OWN branch: safer than --force (refuses if someone else pushed)
```
### The Pull Request (PR) workflow
```
1. git switch -c feature/JIRA-123-orders-scd2     (branch from an up-to-date main)
2. small commits with clear messages
3. git push -u origin feature/…   →   open a PR on GitHub / Azure DevOps
4. CI runs automatically: lint (ruff, shellcheck), tests (pytest), maybe a dbt build / Databricks bundle validate
5. teammates review → you address the comments with new commits
6. approved + green CI → squash-merge into main → delete the branch
7. main triggers deployment to dev/test/prod (CI/CD: syllabus chapter 12)
```
**Good PR habits:** under ~400 changed lines; a description of *what* and *why* plus how you tested it; screenshots of data results or row counts for pipeline changes; no unrelated reformatting.

### Branching strategies
| Strategy | How it works | Fits |
|---|---|---|
| **Trunk-based / GitHub Flow** | Short-lived feature branches → PR → main; main is always deployable | Most modern data teams |
| **GitFlow** | `main` + `develop` + feature/release/hotfix branches | Scheduled releases, larger orgs; heavier |
| **Environment branches** | `dev` → `test` → `prod` branches, promoting by merging | Common in Azure DevOps / ADF / Databricks setups; the risk is drift between branches |

### Commit messages (Conventional Commits)
```text
feat(orders): add SCD2 merge for customer dimension
fix(ingest): handle empty landing files without failing the run
chore: bump pyspark to 3.5.1
docs: explain backfill procedure
```
Format: a short imperative summary (≤ 72 characters) in the subject; the "why" goes in the body. It makes `git log` readable and enables automatic changelogs.

---

## 10. Git in data engineering projects

| Commit to Git | Keep out of Git |
|---|---|
| Pipeline code (PySpark, SQL, dbt models) | Data files and extracts |
| Airflow DAGs, Databricks notebooks (as `.py` source), Asset Bundle YAML | Secrets, `.env`, keys |
| Infrastructure as code (Terraform), CI config | Virtual environments, caches |
| Tests + small fixtures, `requirements.txt` / `pyproject.toml` / lock files | Large binaries, local outputs |
| Docs, README, runbooks | Personal IDE settings |

- **Databricks Git folders (Repos)** connect workspace notebooks to Git branches, and **Asset Bundles** deploy from Git to environments.
- **ADF / Synapse** have Git integration (a collaboration branch plus publish).
- **dbt** projects live in Git, and CI runs `dbt build` on PRs.

---

## Clean up
```console
$ cd .. && rm -rf git-demo
```

---

## Common mistakes
1. Committing secrets or data files
2. Rebasing or force-pushing shared branches
3. `git reset --hard` with uncommitted work you wanted (it's gone; at least check `git stash` and `git reflog`)
4. Huge PRs mixing several changes
5. Working directly on main
6. Leaving conflict markers in files (CI should catch it)
7. Vague commit messages ("fix", "changes", "final_v2")

## Interview questions
1. What's the difference between the working tree, the staging area and a commit?
2. Merge vs rebase: when do you use each? What's the golden rule of rebasing?
3. How do you resolve a merge conflict?
4. `git reset --soft` vs `--mixed` vs `--hard`?
5. How do you undo a commit that's already been pushed to main?
6. What is `git stash` for?
7. What is cherry-pick? Give a use case.
8. `git fetch` vs `git pull`?
9. What branching strategy have you used? Describe your PR process.
10. You committed an API key. What do you do?
11. What does `--force-with-lease` do, and why is it safer than `--force`?

## Try it yourself (answers in [19-solutions.md](19-solutions.md#16-git-advanced))
1. Create a repo, make 3 commits on a feature branch, then use `git rebase -i` to squash them into one (editor: change `pick` to `squash`).
2. Produce a merge conflict on purpose, resolve it by keeping **both** values as two lines, and finish the merge.
3. Commit a "bad" change, push it (to a local bare repo: `git init --bare ../remote.git`, then `git remote add origin ../remote.git`), and undo it the safe way.
4. Use `git reflog` to recover a commit you "lost" with `git reset --hard HEAD~1`.
5. Write a `.gitignore` for a PySpark + Airflow project, and use `git check-ignore -v` to prove `.env` and `output/` are ignored.

**Next:** [17-mini-project-shell-pipeline.md](17-mini-project-shell-pipeline.md)
