"""
Plot up travel time curves for a model

:copyright:
    Mark Panning, mark.panning@gmail.com, 2017
:license:
    None
"""

from obspy.taup import taup_create,TauPyModel
import os
import argparse
import numpy as np
# import matplotlib
# matplotlib.use('Agg')
import matplotlib.pyplot as plt
import pylab as P

parser = argparse.ArgumentParser(
    description='Plot up travel times for a velocity model.')

parser.add_argument('modelfile', help='model file in nd or tvel format')
parser.add_argument('outfile', nargs='?', default='tt.png',
                    help='output image file')

args = parser.parse_args()

(filebase, fileext) = os.path.splitext(os.path.basename(args.modelfile))
taupfile = "{}/{}.npz".format(os.getcwd(),filebase)

try:
    model = TauPyModel(model=taupfile)
except IOError:
    taup_create.build_taup_model(args.modelfile, os.getcwd())
    model = TauPyModel(model=taupfile)

distances = np.arange(1.0,111.0,1.0)

fig=plt.figure()
for distance in distances:
    print 'Working on distance ', distance
    try:
        arrivals = np.array(model.get_travel_times(source_depth_in_km=0.0,
                                                   distance_in_degree=distance,
                                                   phase_list=['P', 'S']))
    except: # if taup fails with a Python error, go to next distance
        continue
    print 'taup finished for distance ', distance
    names = np.array([arrivals[j].name for j in range(len(arrivals))])
    try:
        P_times = np.array([arrivals[names == 'P'][j].time 
                            for j in range(len(arrivals[names == 'P']))])
    except IndexError:
        P_times = []
    dist = np.full_like(P_times, distance)
    plt.plot(dist, P_times, 'or')
    try:
        S_times = np.array([arrivals[names == 'S'][j].time 
                            for j in range(len(arrivals[names == 'S']))])
    except IndexError:
        S_times = []
    dist = np.full_like(S_times, distance)
    plt.plot(dist, S_times, 'ob')

# plt.show()
P.savefig(args.outfile)


