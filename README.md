# TenderCopilot
If you have a new kind of PDF:

Put it in sample-data\tenders\ and run python report.py on it. That shows which method read which pages, and which pages it skipped.
Hand-type 5 to 10 rows into sample-data\expected-rows\<name>.csv and run python ..\evals\score.py <name>.
Fix what fails. If it's only a new column name (for example "Qty" vs "Nos"), add it to the HEADINGS list in table_extractor.py. If the layout is different, a new reader method is needed, and you send me inspect_words.py output for a page.