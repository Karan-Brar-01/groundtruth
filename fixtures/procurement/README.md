# Paraguay OCDS ingestion fixture

`paraguay-ocds-small.json` is deterministic synthetic OCDS-shaped data. It uses Paraguay's
registered OCID prefix only to exercise parsing; it is not a real DNCP contracting process and
must never be presented as public evidence.

The package deliberately includes one relatively complete process and one process with optional
sections missing. Tests do not download data from the internet.
