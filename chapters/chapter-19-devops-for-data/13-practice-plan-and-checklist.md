# 13: Practice Plan and Checklist

## 6-day plan (about 2 hours a day)
| Day | Do | Done when |
|---|---|---|
| 1 | Install Docker and Terraform (README); lesson 01, lab 01, exercises 1–3 | You can explain every line of the production Dockerfile |
| 2 | Lesson 02, lab 02, exercises 4–7 | You can write a compose file with healthchecks and explain the networking |
| 3 | Lesson 03, lab 03, exercises 8–11 | You can read a CronJob manifest and spot unsafe settings |
| 4 | Lessons 04–05, labs 04–05, exercises 12–15 | You can sketch a CI/CD pipeline with OIDC and a bundle with dev/prod targets |
| 5 | Lessons 06–07, labs 06–07, exercises 16–19 | You can run plan/apply, explain state, drift, locking and partial destroys |
| 6 | Lessons 08–09: `./run_local.sh`, one "make it yours" item, exercises 20–22, interview questions | You can tell the release pipeline story and defend an environment strategy |

After this chapter: put the CI workflow into a throwaway GitHub repository of your own and watch it run, then add OIDC to a free-tier AWS or Azure account and deploy the dev lake for real (budget alert first, destroy afterwards).

## Roadmap checklist (Chapter 19)
- [ ] **Docker:** images, containers, Dockerfile → [01](01-docker-images-containers.md)
- [ ] docker-compose (run Kafka and Airflow locally) → [02](02-docker-compose.md), exercise 7
- [ ] **Kubernetes:** pods, deployments, services (awareness level) → [03](03-kubernetes-awareness.md)
- [ ] **CI/CD:** GitHub Actions / Azure DevOps (lint → test → deploy) → [04](04-ci-cd-github-actions-azure-devops.md)
- [ ] Databricks Asset Bundles for deploying jobs → [05](05-databricks-asset-bundles.md)
- [ ] **Terraform:** providers, resources, state → [06](06-terraform-basics.md)
- [ ] Terraform modules (S3 bucket ran; storage account and Databricks workspace ⚠️ NOT RUN) → [07](07-terraform-modules-environments.md)
- [ ] Environment strategy: dev → test → prod → [08](08-environment-strategy.md), [09](09-mini-project-release-pipeline.md)

## Self-check before moving on
- [ ] I can build an image under 250 MB that runs as non-root, and explain why each line is there.
- [ ] I can explain why a compose job fails on the first start and how healthchecks fix it.
- [ ] I can name the Kubernetes object for a batch job, a service and a config value, and read OOMKilled.
- [ ] I can draw a CI/CD pipeline with required checks, an artifact built once, OIDC and a prod approval.
- [ ] I can explain Terraform state, locking, drift, `-detailed-exitcode` and why destroy isn't transactional.
- [ ] I can describe what differs between dev, test and prod and what must not.

Next: [Chapter 20: Data Quality, Governance & Observability](../chapter-20-data-quality-governance-observability/README.md)
