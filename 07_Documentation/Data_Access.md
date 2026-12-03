# Data access and reproduction

Source references (not redistributed):

- [DFPD Foodgrains Bulletin, December 2025](https://dfpd.gov.in/WriteReadData/FoodBulletinUploadDocuments/8cc19261-0d0a-4ca7-b589-ab8708fb1b4d_Foodgrains%20Bulletin%20for%20December%2C%202025.pdf)
- [DFPD-hosted September 2026 stock statement](https://dfpd.gov.in/WriteReadData/Other/f1fec406-5633-482f-8ead-7b1953b0a2cf.pdf)
- [RBI Table 97](https://rbi.org.in/scripts/PublicationsView.aspx?id=23546)

Permission to redistribute these exact extracts and derivative payloads has not been confirmed. Obtain lawful access and appropriate permissions independently. The [DFPD copyright policy](https://dfpd.gov.in/copyright-policy/en) and [RBI disclaimer](https://rbi.org.in/scripts/Disclaimer.aspx) should be checked for applicable terms. Do not infer permission merely because a source is publicly accessible.

Local inputs required by the fixed-scope scripts: ten source CSVs in `01_Data/Source_Extracts/`, `06_Reports/source_validation.json` and `06_Reports/02_history_expansion_audit.json`. The source verification script checks the baseline subset; the expansion script is deliberately withheld because it embeds source observations. The schema and view SQL are inspectable without data. For authorized local reproduction, use Python 3.10+, MySQL 8, a separate project environment and a fresh target database; the database builder stops if the target exists. Use the original local Excel and Tableau artifacts for Step 24.

Run from repository root, after supplying the authorized inputs and installing requirements:

```cmd
python 02_Python\verify_source_extracts.py
python 02_Python\03_Audit_FCI_Data.py
python 02_Python\04_Prepare_FCI_Data.py
python 02_Python\05_Explore_FCI_Data.py
python 02_Python\07_Build_FCI_MySQL.py --dry-run
python 02_Python\08_FCI_SQL_Business_Intelligence.py --offline-test
```

The two offline commands do not connect to MySQL. Live load, live SQL views, and final reconciliation need appropriate credentials and the actual local deliverables. No secret values are stored in the scripts.

The output gallery contains actual Tableau and Excel screenshots with reported values visible, including sampled filter and tooltip evidence. It does not provide source CSVs, Hyper extracts or downloadable workbooks. Permission to redistribute these source-derived visuals has not been confirmed; verify applicable permissions before publishing or reusing them.
