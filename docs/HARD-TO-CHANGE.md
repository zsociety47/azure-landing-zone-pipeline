# Choices that are hard to change later

Read this before changing names or starting the next stage. Full reasoning is in DESIGN.md. This is not a list of every resource.

## Names
| What | Name | Built in stage |
|---|---|---|
| Name ending used on top-level names | `zeon01` | 1 |
| Region | East US | 1 |
| Platform resource group | `rg-platform-zeon01` | 1 |
| Lab state resource group | `rg-labstate-zeon01` | 1 |
| Lab state storage account | `stlabstatezeon01` | 1 |
| Shared state account (already exists) | `sttfstatezeon01` | before |

Azure does not let you rename these. A change means delete and rebuild.

## Where Terraform keeps its records
| Records for | Account / container | File |
|---|---|---|
| Platform | `sttfstatezeon01` / `tfstate-landingzone` | `landing-zone-platform.tfstate` |
| Management | `sttfstatezeon01` / `tfstate-management` | `landing-zone-management.tfstate` |
| Each lab | `stlabstatezeon01` / `lab-<name>` | set by the lab |

## Who can do what, and where
| Identity | Signs in from (GitHub) | Can do | Where |
|---|---|---|---|
| `id-platform` | `platform-apply` environment | Contributor, Resource Policy Contributor, limited role granting | subscription |
| | | write state | `tfstate-landingzone`, `tfstate-management` |
| `id-platform-plan` | plan job on `main` | read only | subscription, platform state container, `tfstate-management` |
| `id-teardown` | `lab-teardown` environment | read and delete (custom role) | each lab group, given in stage 4 |
| `id-workload-<lab>`, `id-plan-<lab>` | `lab-apply-<lab>`, `lab-plan-<lab>` | apply, plan | that lab, stage 4 |

GitHub sign-in is tied to this repository's name and number. Renaming or moving the repository, or renaming an environment, breaks sign-in until the code is updated.

## Stages
1. By hand: platform group, lab state storage, the three platform identities, their permissions, the teardown role.
2. Pipeline: logs, diagnostic setting, budget, alerts, Defender free tier.
3. Pipeline: audit policies.
4. One test lab and the teardown test, then the delete lock by hand.

## Still to confirm, before the stage that uses it
- Budget amount 50 is a placeholder (stage 2).
- Lab network range `10.80.0.0/16` and the spoke names are placeholders (stage 4).
