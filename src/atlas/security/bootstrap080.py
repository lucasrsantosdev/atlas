"""Interactive initial tenant administrator provisioning."""
import argparse
import getpass
import os
from atlas.domains import DOMAINS
from atlas.security.enterprise_accounts import Accounts, ROLES

def main():
    parser=argparse.ArgumentParser();parser.add_argument('tenant');parser.add_argument('user');args=parser.parse_args()
    password=getpass.getpass('Password (12+ characters): ')
    if password!=getpass.getpass('Repeat password: '):raise SystemExit('Passwords differ')
    Accounts(os.getenv('ATLAS_ACCOUNT_DB','data/platform080/accounts.db')).create(args.tenant,args.user,password,DOMAINS,ROLES)

if __name__=='__main__':main()
