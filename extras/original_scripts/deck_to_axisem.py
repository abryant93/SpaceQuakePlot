#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Convert deck model format to axisem format.

:copyright:
    Martin van Driel, Martin@vanDriel.de, 2017
:license:
    None
"""
import argparse

parser = argparse.ArgumentParser(
    description='Convert deck model format to axisem format.')

parser.add_argument('input', help='file to read')
parser.add_argument('output', help='new file to write')

args = parser.parse_args()

bmap = {True: 'T', False: 'F'}

with open(args.input) as fin:
    with open(args.output, 'w') as fout:
        lines = fin.readlines()

        name = lines[0].rstrip()
        ani = bool(lines[1].split()[0])
        fref = float(lines[1].split()[1])
        idxcrust = int(lines[2].split()[3])

        if not ani:
            raise NotImplementedError()

        if not fref == 1.:
            raise ValueError()

        fout.writelines(['NAME %s\n' % name,
                         'ANELASTIC T\n',
                         'ANISOTROPIC T\n',
                         'UNITS m\n',
                         'COLUMNS radius rho vpv vsv qka qmu vph vsh eta\n'])
        fout.writelines(
            ['  %7.0f.%9.2f%9.2f%9.2f%9.1f%9.1f%9.2f%9.2f%9.5f\n' % tuple(map(float, l.split())) for l in lines[3:]])

