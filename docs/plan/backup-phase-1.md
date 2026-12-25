# Backup lab phase 1: one-page plan

Draft, 24 December 2026. Cloud files only. Nothing is built yet. Designed with HIPAA (Health Insurance Portability and Accountability Act) safeguards in mind; synthetic data only.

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

## Still open

- Decided 25 December: old versions are removed at 365 days. Azure counts the age from when the version was written, so a file close to 365 days old has little protection after an overwrite or delete. The recovery runbook must say this.
- Decided 25 December: test files are uploaded by a script, run by hand with identity sign-in, which makes made-up files and saves their fingerprints.
- Decided 25 December: the daily email is sent by a Logic App in the lab, using the platform's shared Outlook connection (the same pattern as the cost lab).
- Whether the alert fires when there is no data at all (not yet checked).
- Decided 25 December: the platform creates the storage log link through a switch in its lab list, off by default. It is turned on after the lab's first apply (then the platform's lab setup is applied again) and turned off before teardown. No code exists yet.
- Decided 25 December: file access is one role (Storage Blob Data Contributor) granted by hand on this one storage account after it is built. It is removed before teardown, and the teardown check confirms it is gone.
- Decided 25 December: soft delete keeps deleted versions for 30 days.
- Decided 25 December: one container, with the name prefixes `documents/`, `database-exports/` and `application-files/`.
