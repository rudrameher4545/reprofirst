Traceback (most recent call last):
  File "import_contacts.py", line 12, in <module>
    rows = parse(open("contacts.csv").read())
  File "csv_parser/parser.py", line 15, in parse
    raise ValueError(f"Row has {len(cells)} cells, expected {len(header)}")
ValueError: Row has 4 cells, expected 3

contacts.csv:
name,city,phone
Rudra,"Bhubaneswar, Odisha",9999
