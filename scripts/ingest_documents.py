import sys
from run_validation import main
if __name__=='__main__':
    sys.argv.append('--ingest-only'); main()
