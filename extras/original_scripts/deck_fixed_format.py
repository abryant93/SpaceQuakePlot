#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Ensure fixed format for deck models according to Mineos Doc.

:copyright:
    Martin van Driel, Martin@vanDriel.de
:license:
    None
"""
import argparse

parser = argparse.ArgumentParser(
    description='Ensure fixed format for deck models according to Mineos Doc.')

parser.add_argument('input', help='file to read')
parser.add_argument('output', help='new file to write')

args = parser.parse_args()

with open(args.input) as fin:
    with open(args.output, 'w') as fout:
        lines = fin.readlines()
        fout.writelines(lines[:3])
        fout.writelines(
            ['%7.0f.%9.2f%9.2f%9.2f%9.1f%9.1f%9.2f%9.2f%9.5f\n' % tuple(map(float, l.split())) for l in lines[3:]])

