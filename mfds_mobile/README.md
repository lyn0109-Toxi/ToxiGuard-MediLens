# MediLENS mobile MFDS adapter

The Python lookup and label parsing modules in this directory are shared from
the local MediLENS mobile source (`mobile/server`, December 8, 2026), packaged
with relative imports so the legacy Streamlit label modules remain independent.

`ingredient-index.sqlite3.gz` losslessly bundles the mobile app's public MFDS roster snapshot from
December 7, 2026. Its verified metadata records 42,701 source rows, 35,174 current
finished products, 33,984 indexed products, and 248,784 excipient roster entries.
It is a partial dated index. It contains product identities and ingredient names,
not patient data or inferred ingredient amounts. Source:
https://nedrug.mfds.go.kr/searchDrug

On first use, the package decompresses the archive to a private temporary file.
It verifies the exact 25,714,688-byte size and SHA-256
`95e588377644129dbc8e1db82e624491c0ae8359c6603baff7efe0d73e28b03d`
before opening SQLite read-only. The archive is capped at 8 MiB, and decompression
stops after the expected size plus one byte. An explicit `MFDS_INGREDIENT_INDEX`
continues to select an uncompressed local SQLite file without fallback.

`mfds-standard-names.json` retains the mobile app's source records; reviewed
bilingual name groups are in `ingredientAliases.json`. Ingredient concentrations,
grades, salts, hydrates, strength denominators, and declared equivalent amounts
remain distinct. Current product details and barcode matching use exact official
records and retain source anchors. Missing or unpublished amounts remain missing.

The package API exports `search`, `get_product`, `parse_scan`, `scan_photo`, and
`barcode_matches`. Optional `MFDS_SERVICE_KEY` stays server-side; public lookup and
the snapshot do not need it. Only `source='live'` performs live search. Scanned QR
URLs are parsed as identifiers and are never followed.

The package-local HTTPS opener preserves the mobile server's macOS certificate
rule: without explicit `SSL_CERT_FILE`/`SSL_CERT_DIR`, it uses the system's
`/etc/ssl/cert.pem`. Certificate and hostname verification remain enabled. Other
platforms and explicit certificate configurations use Python's standard trust.
