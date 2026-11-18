# Procurement ingestion fixtures

## Punjab e-Procurement (NIC GePNIC) fixture

`punjab-eproc-small.json` is deterministic synthetic data modeled on the schema and fields
of the Government of Punjab e-Procurement portal ([eproc.punjab.gov.in](https://eproc.punjab.gov.in/nicgep/app?page=Home&service=page)).
It exercises tender identification (Tender ID, Tender Reference Number), hierarchical organisation chains
(e.g., Department of Local Government, PWD Buildings & Roads, Department of Water Resources),
bidding details, and contract award records across Punjab districts (Ludhiana, Bathinda, Amritsar).

## Paraguay OCDS ingestion fixture

`paraguay-ocds-small.json` is deterministic synthetic OCDS-shaped data. It uses Paraguay's
registered OCID prefix only to exercise parsing; it is retained for compatibility tests.
Tests do not download data from the internet.
