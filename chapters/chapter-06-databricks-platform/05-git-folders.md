# 05: Git folders

> In Chapter 3 you learned Git on the command line. **Git folders** (once called **Repos**) bring Git inside the Databricks workspace, so notebooks and code have history, branches and pull requests like any other software. This short lesson shows how it works and where it stops.

## What you'll learn
- What a Git folder is and why teams use one
- The everyday flow: clone → branch → edit → commit → push → pull request
- What Git folders don't do (merge conflicts, CI/CD)
- How a team usually lays out a data repo

---

## 1. What a Git folder is

A **Git folder** is a folder in the workspace linked to a remote Git repository (GitHub, GitLab, Azure DevOps, Bitbucket, ...). Files inside it are real files in the repo, and notebooks are stored as source files (lesson 02).

| Without Git | With a Git folder |
|---|---|
| Notebook history is just "revision history" in one workspace | Full Git history, shared by everyone |
| Copy-paste between dev and prod | Same code, deployed from a branch or tag |
| No review | Pull requests and code review |
| A deleted user's folder can vanish | Code lives in the remote repo |

The old name **Repos** is still all over blog posts and code. It's the same feature.

---

## 2. The everyday flow

```
GitHub repo foodrun-data
       │  1. clone (once)
       ▼
/Workspace/Users/you/foodrun-data     ← your Git folder
       │  2. create branch feature/bronze-autoloader
       │  3. edit notebooks, run them on dev data
       │  4. commit + push (Git dialog in the UI)
       ▼
GitHub: open a pull request → review → merge to main
       │
       ▼
CI/CD deploys main to prod (bundles, lesson 16)
```

Step by step in the UI (button names ⚠️ VERIFY on your screen):

1. **Settings → Linked accounts:** connect your Git provider (a personal access token or the GitHub app).
2. **Workspace → Create → Git folder:** paste the repo URL.
3. Open the folder, click the **branch name** button to open the Git dialog. Create a branch.
4. Edit files. The Git dialog lists changed files with a diff.
5. Write a commit message, **Commit & Push**.
6. Open the pull request on GitHub itself.

Each person should have **their own** Git folder clone, in their own user folder. If two people share one Git folder, they share one working copy and overwrite each other's changes.

---

## 3. Limits to know

| Limit | What to do instead |
|---|---|
| Complex merge conflicts are awkward in the UI | Resolve them in your IDE or on GitHub |
| Git folders don't **deploy** anything by themselves | Use bundles + CI/CD (lesson 16, Chapter 19) |
| Very large files and repos are slow or blocked (⚠️ VERIFY size limits) | Keep data out of Git; data goes in volumes |
| Secrets must never be committed | Use secret scopes (lesson 13) |

A production job should not run code from someone's personal Git folder. Either deploy with a bundle, or point the job's task at the Git repo and a branch/tag directly (jobs can check out code from Git themselves, ⚠️ VERIFY "Git source" in jobs).

---

## 4. A typical repo layout

This chapter's project is laid out the way many teams do it:

```
project/
├── databricks.yml              ← bundle config (lesson 16)
├── resources/foodrun.yml       ← jobs and pipelines as YAML
├── databricks/                 ← notebooks and pipeline source
│   ├── 00_unity_catalog_setup.sql
│   ├── 01_autoloader_bronze.py
│   └── 03_lakeflow_pipeline.py
├── local/                      ← plain PySpark you can run and test on a laptop
└── tests/                      ← unit tests (Chapter 19)
```

(In this chapter's project, `databricks.yml` and `resources/` sit inside `databricks/`, and there is no `tests/` folder yet.)

### Try it
1. Create an empty GitHub repo `foodrun-data`.
2. In Free Edition, link your GitHub account and create a Git folder from that repo (⚠️ VERIFY Git folders are available on Free Edition).
3. Make a branch, add a notebook `hello.py` with one `%md` cell, commit and push.
4. Open the file on GitHub. Find the `# Databricks notebook source` line.

---

## Summary

- **Git folder** = a workspace folder linked to a Git repo (old name: Repos).
- Flow: clone → branch → edit → commit/push → pull request → merge.
- One clone per person; resolve hard conflicts outside the UI.
- Git folders hold code; **bundles + CI/CD** deploy it.

**Next:** [06: Reading files: CSV, JSON and Parquet](06-reading-files.md)
