# release

Release pipeline: allowlist-only export of the artefacts that may ship (site data, data package). Raw data, harvest/db and anything not explicitly allowlisted never ship; the release step verifies this before producing output.
