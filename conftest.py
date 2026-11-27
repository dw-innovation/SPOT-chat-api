# Keep pytest out of data/ (data/work/ holds clones of other repositories with their own tests).
collect_ignore = ["data"]

# The service token (session 19): the tests run with the check off unless a test turns it on.
import os

os.environ.setdefault("SERVICE_AUTH", "off")
