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

## Vulnerability disclosure

For a security vulnerability, please keep the details private until a fix is published or 90 days have
passed since your report, whichever comes first. A confirmed vulnerability is fixed as soon as possible,
normally within 30 days; the fix is then described in a published security advisory on GitHub, crediting
the reporter if they wish. If a fix takes longer, you will be told why and when to expect it.

## Factual errors in public records

Wrong numbers, wrong organisation data or broken sources can be reported as a public issue:
<https://github.com/transparence-suisse/transparence-suisse/issues>. Do not put personal data in a public issue.

## Scope

The site is static (no scripts, no forms, no cookies, no external requests) and is built by GitHub Actions
from this repository. Raw harvest caches, the unredacted ledger and the local lead files are never in this
repository or in a release.

## Known limits (accepted)

- GitHub Pages cannot send HTTP security headers. The Content-Security-Policy is a `<meta>` tag, which
  cannot carry `frame-ancestors`, so the pages can be framed by another site. The site has no logins,
  forms or actions a framing page could trigger, so this is accepted.
- Dependencies are pinned by lockfiles and only adopted after a seven-day cooldown (Dependabot and
  `exclude-newer` for uv). A security fix can therefore arrive with a delay. Dependabot security updates
  skip Dependabot's cooldown, but the uv cutoff still applies to Python packages: an urgent fix younger
  than seven days is applied by hand, overriding the cutoff for that one lock run.
