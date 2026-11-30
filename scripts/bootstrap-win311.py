#!/usr/bin/env python3
"""Copy a local installed WfW 3.11/TCP-IP drive into shared test tools."""
import argparse
from pathlib import Path
from win311_environment import DEFAULT, TEMPLATE, claim, prepare

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--environment', type=Path, default=DEFAULT)
    parser.add_argument('--from-dir', type=Path, default=TEMPLATE)
    args = parser.parse_args()
    root = args.environment.expanduser().resolve()
    with claim(root):
        prepare(root, args.from_dir, Path(__file__).resolve().parents[1])
    print('Prepared ' + str(root))
    print('Run: python3 scripts/run-windows16.py --build')

if __name__ == '__main__':
    main()
