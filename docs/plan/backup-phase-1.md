# Backup lab phase 1: one-page plan

Planned 24 December 2026. Built and proven; still running as of 31 December. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind; synthetic data only.

**Story:** a healthcare company needs records back after someone overwrites or deletes them.

| Claim to prove | Test | Proof | Needs days? |
|---|---|---|---|
| An overwritten file comes back | Upload, overwrite, restore the old version | Fingerprints match; restore time measured | No |
| A deleted file comes back | Delete, then copy the earlier version back | Same check | No |
| Access uses identity, not shared keys | Try with identity, then with a key | One works, one is refused | No |
| A copy is set up in a second region | Check the setting and last sync time | Script output; failover is not tested | No |
| Old files are set to move to cheaper storage | Review the rule (cool 30 days, archive 90, delete 365; old versions 365) | The rule only; moves are not proven | No |
| The daily email reports real results | Upload, then wait | Arrives two days in a row and matches the files | Yes |
| You are told when uploads stop | Stop uploading for over 24 hours | The alert arrives | Yes |
| Logs show what happened | Query for the upload and delete | Script fails if the result is empty | No |
| Teardown leaves nothing behind | Run teardown | Teardown check passes | No |

## Decided

- Decided 25 December: old versions are removed at 365 days. Azure counts the age from when the version was written, so a file close to 365 days old has little protection after an overwrite or delete. The recovery runbook must say this.
- Decided 25 December: test files are uploaded by a script, run by hand with identity sign-in, which makes made-up files and saves their fingerprints.
- Decided 25 December: the daily email is sent by a Logic App in the lab, using the platform's shared Outlook connection (the same pattern as the cost lab).
- Decided 25 December: the platform creates the storage log link from its management code, through a switch that is off by default. It is turned on after the lab's first apply and off before teardown. That code is applied by an identity that can already create it.
- Decided 25 December: file access is one role (Storage Blob Data Contributor) granted by hand on this one storage account after it is built. It is removed before teardown, and the teardown check confirms it is gone.
- Decided 25 December: soft delete keeps deleted versions for 30 days.
- Decided 25 December: one container, with the name prefixes `documents/`, `database-exports/` and `application-files/`.
- Decided 25 December: the uploads-stopped alert reads the storage account, not the shared log store, so no identity gets a new permission.

## Still open

- Whether the alert fires when there is no data at all (not yet checked).
