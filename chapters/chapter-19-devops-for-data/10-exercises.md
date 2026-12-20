# 10: Exercises

> 22 exercises. Docker must be running for the hands-on ones; the Terraform ones start the moto emulator through the labs' helpers. Solutions in [11-solutions.md](11-solutions.md); exercises 6, 11, 14 and 20 are checked by `python solutions/solutions.py`.

## A. Docker and Compose (lessons 01–02)
1. Explain the difference between an image, a container, a tag and a digest. Why should a Kubernetes manifest not use `:latest`?
2. Reorder this Dockerfile so a code change doesn't reinstall dependencies, and list two other problems in it:
   ```dockerfile
   FROM python:3.12
   COPY . /app
   RUN pip install -r /app/requirements.txt
   ENV DB_PASSWORD=hunter22
   CMD python /app/main.py
   ```
3. A teammate wants to pass a private PyPI token with `ARG PIP_TOKEN` during the build. What's the risk, and what do you do instead?
4. The FoodRun ETL container works locally but in Compose it fails with "connection refused" on the first `up`, and works on a retry. Explain why and give the fix.
5. Inside the compose network the ETL connects to `postgres:5432`, but from your laptop you use `localhost:55432`. Explain both.
6. Using `parse_orders` from the app, predict which rows of this file are rejected and whether `--max-reject-ratio 0.05` lets the job pass. Then run it (solutions script).
   ```
   1,pune,100.00,delivered | 2,Pune,-5,delivered | 3,delhi,70.00,DELIVERED | 3,delhi,70.00,delivered
   4,mumbai,abc,delivered  | 5,mumbai,40.00,lost  | 6,pune,50.00,cancelled
   ```
7. Write a compose file for local Kafka (one broker, KRaft) plus a UI, reachable by containers as `kafka:9092` and from your laptop as `localhost:9094`. Which setting makes both work?

## B. Kubernetes (lesson 03)
8. A Spark executor pod shows `OOMKilled` with exit code 137. What happened, and what two things can you change?
9. Your nightly CronJob ran twice in parallel and wrote duplicate rows. Which settings prevent overlap, and what property of the job makes duplicates harmless anyway?
10. Why are Kubernetes Secrets in git a problem even though they're "encoded"? What do teams use instead?
11. Extend the policy check: every Job and CronJob must set `backoffLimit` and `activeDeadlineSeconds`. Run it against both manifests in `k8s/`.

## C. CI/CD (lesson 04)
12. Draw FoodRun's CI job graph. Which job can run in parallel with the others, and why is `build-image` last?
13. A deploy workflow uses `AWS_ACCESS_KEY_ID` and `AWS_SECRET_ACCESS_KEY` stored as repository secrets. What's wrong with that, and how does OIDC fix it? What should the IAM role's trust policy restrict?

## D. Databricks Asset Bundles (lesson 05)
14. Add a `test` target to the bundle: production mode, its own workspace host, catalog `foodrun_test`, 4 workers. Render it with `bundle_render.py` (or via the solutions script).
15. Why do jobs in the prod target run as a service principal instead of the engineer who deployed them?

## E. Terraform (lessons 06–07)
16. In lab 06, `terraform plan -detailed-exitcode` returned 2 after someone suspended versioning. Write the scheduled CI job that would detect this every night and alert.
17. The module's ETL policy grants `s3:GetObject` and `s3:PutObject` on both `raw/*` and `curated/*`. Tighten it so the job can only read raw and only write curated, then re-apply dev and confirm the plan shows one in-place update.
18. A plan shows `-/+ aws_s3_bucket.lake (forces replacement)` because someone changed the bucket name. What do you do?
19. Explain the partial destroy in lab 07. Then add `prevent_destroy` to the lake bucket in prod and show what `terraform destroy` does now.

## F. Environments and release (lessons 08–09)
20. Write a function `can_promote(digest, target)` that allows promotion only if the same digest passed its smoke test in the environment directly below. Test it on a small history.
21. Plan a column rename (`amount` → `gross_amount`) in a table read by three dashboards and one ML feature job, without breaking anyone.
22. Make it yours: do one item from the mini project's "Make it yours" list and record what stage stopped the pipeline and why.

---

**Next:** [11: Solutions](11-solutions.md)
