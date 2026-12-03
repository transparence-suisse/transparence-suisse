# Security and privacy reports

## What to report privately

Use the private report form: <https://github.com/transparence-suisse/transparence-suisse/security/advisories/new>.
Only the maintainer sees it. Report there, and not in a public issue:

- anything that concerns a natural person: a private individual who is named or identifiable in the site,
  the release bundle or the repository, a contact detail, or a person named on facts that two registers do
  not both state;
- a security problem in the site, the build or the repository (for example a leaked credential, a way to
  change what the site publishes, or a workflow that runs untrusted code).

Please include the page, file or record (file and `source_record_id`, or the observation id) and, for
data, what the source says.

## What happens next

- Acknowledgement within 7 days.
- A record concerning a natural person is withheld first and checked afterwards: it is removed from the
  next release and the site is rebuilt. If it turns out to be correct and publishable, it can return.
- Confirmed errors are listed in `docs/CORRECTIONS.md` with the date and the reason, without repeating
  personal data.

## Factual errors in public records

Wrong numbers, wrong organisation data or broken sources can be reported as a public issue:
<https://github.com/transparence-suisse/transparence-suisse/issues>. Do not put personal data in a public issue.

## Scope

The site is static (no scripts, no forms, no cookies, no external requests) and is built by GitHub Actions
from this repository. Raw harvest caches, the unredacted ledger and the local lead files are never in this
repository or in a release.
