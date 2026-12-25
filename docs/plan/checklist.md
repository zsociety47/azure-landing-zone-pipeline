# Checklist: what is left

Updated 25 December 2026. Each commit, merge, apply, Azure change and teardown waits for approval.

## 26 and 27 December
- [ ] Cost: 8:00 AM Eastern email, 26 December
- [ ] Cost: 8:00 AM Eastern email, 27 December
- [ ] Backup: 8:00 AM email on 26 December shows 12 uploads (5 documents, 4 database exports, 3 application files)
- [ ] Backup: uploads-stopped alert arrives on 26 December, about 1:30 to 2:30 PM (assumed; upload nothing before then)

## Uptime monitor
- [x] One-page plan, test page choice and log location
- [x] Cursor: platform change in a draft pull request
- [ ] Review and merge
- [ ] Apply the platform part, then run its verify script
- [ ] Register the Microsoft.App provider
- [ ] Approve the labs apply, then run its verify script
- [ ] Cursor: monitor code, in its own pull request
- [ ] Apply, verify, break the page, measure detection time, take screenshots
- [ ] Teardown and confirm the group is empty

## Close out backup and cost
- [ ] Screenshots while the labs are up
- [ ] Backup: remove the by-hand data role, switch off the log link, then tear down
- [ ] Cost: tear down when decided

## Later
- [ ] Inventory tracker (second platform change first), then add it to the uptime monitor
- [ ] Network (hub and spoke) and backup phase 2
- [ ] Delete lock on the state group
- [ ] README-only repo per lab
- [ ] Videos and LinkedIn posts
- [ ] Bring the two backup explainer documents up to date
