#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Convert deck model format to nd format.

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
        nlay = int(lines[2].split()[0])
        idxinner = int(lines[2].split()[1])
        idxouter = int(lines[2].split()[2])
        idxcrust = int(lines[2].split()[3])
        radius = float(lines[nlay+2].split()[0])

        if not ani:
            raise NotImplementedError()

        if not fref == 1.:
            raise ValueError()

        # fout.writelines(['NAME %s\n' % name,
        #                  'ANELASTIC T\n',
        #                  'ANISOTROPIC T\n',
        #                  'UNITS m\n',
        #                  'COLUMNS radius rho vpv vsv qka qmu vph vsh eta\n'])
        # fout.writelines(
        #     ['  %7.0f.%9.2f%9.2f%9.2f%9.1f%9.1f%9.2f%9.2f%9.5f\n' % tuple(map(float, l.split())) for l in lines[3:]])

        # fout.write('/* ' + name + ' */\n')
        for line in lines[-1:idxcrust+2:-1]:
            depth = radius - float(line.split()[0])
            (rho, vp, vs) = tuple(map(float, line.split()[1:4]))
            fout.write('%.2f %.2f %.2f %.2f\n' % (depth*1.e-3, vp*1.e-3,
                                                  vs*1.e-3, rho*1.e-3))
        fout.write('mantle\n')
        for line in lines[idxcrust+2:idxouter+2:-1]:
            depth = radius - float(line.split()[0])
            (rho, vp, vs) = tuple(map(float, line.split()[1:4]))
            fout.write('%.2f %.2f %.2f %.2f\n' % (depth*1.e-3, vp*1.e-3,
                                                  vs*1.e-3, rho*1.e-3))
        fout.write('outer-core\n')
        for line in lines[idxouter+2:idxinner+2:-1]:
            depth = radius - float(line.split()[0])
            (rho, vp, vs) = tuple(map(float, line.split()[1:4]))
            fout.write('%.2f %.2f %.2f %.2f\n' % (depth*1.e-3, vp*1.e-3,
                                                  vs*1.e-3, rho*1.e-3))
        if (idxinner > 0):
            fout.write('inner-core\n')
            for line in lines[idxinner+2:2:-1]:
                depth = radius - float(line.split()[0])
                (rho, vp, vs) = tuple(map(float, line.split()[1:4]))
                fout.write('%.2f %.2f %.2f %.2f\n' % (depth*1.e-3, vp*1.e-3,
                                                      vs*1.e-3, rho*1.e-3))
        else: # Output dummy inner-core line
            fout.write('inner-core\n')
            depth = radius - float(lines[3].split()[0])
            (rho, vp, vs) = tuple(map(float, line.split()[1:4]))
            fout.write('%.2f %.2f %.2f %.2f\n' % (depth*1.e-3, vp*1.e-3,
                                                  vs*1.e-3 + 0.1, rho*1.e-3))
        fout.close()
            

        

