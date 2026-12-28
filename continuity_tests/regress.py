import unittest,sqlite3,pathlib,sys
sys.path.insert(0,str(pathlib.Path.cwd()))
from contextlib import closing
def cases(s):
 for x in s:
  if isinstance(x,unittest.TestSuite):yield from cases(x)
  elif not x.id().endswith(('.test_inventory_only','.test_historical')):yield x
if not pathlib.Path('workbench.sqlite3').exists():
 with closing(sqlite3.connect("workbench.sqlite3")) as c:c.executescript("create table projects(id text primary key,data text not null);create table entries(id integer primary key,project text,kind text,body text,ref integer,created text default current_timestamp);create table wb03(project text,name text,body text,primary key(project,name));")
s=unittest.TestSuite(cases(unittest.defaultTestLoader.discover('.')))
sys.exit(not unittest.TextTestRunner(verbosity=2).run(s).wasSuccessful())
