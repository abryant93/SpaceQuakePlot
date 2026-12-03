#adapted from online
#adapted for the high pressure ice study with Baptiste and others Spring 2023
#Andrea Bryant

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.transforms import blended_transform_factory
from obspy import read, Stream
from obspy.geodetics import gps2dist_azimuth
import glob


src_dep = '470km'
tbs = [251.12, 261.2, 265.35, 266.5, 266.7, 267.8]
#tb = 267.8 # options are 251.12K (161km), 261.2K (100km), 265.35K(70km), 266.5K (61km), 266.7K( 59.3km), 267.8K(50.3km)
shell_deps = ['161km', '100km','70km','61km', '59.3km', '50.3km']
date = '4/5/2023'
orientation = 'Z' # Z=vertical, E=radial, N=transverse

for tb,shell_dep in zip(tbs,shell_deps):
    run = f'{tb}'


    all_z_data = glob.glob(f"/Users/andreabryant/Library/CloudStorage/Box-Box/Baptiste_HPI_data/D470km_quakes/SAC_files_D470km_tb{tb}K/*MX{orientation}*.SAC")
    all_z_data.sort()

    path = '/Users/bryanas1/Box/Titan Stuf/'

    nums = np.arange(0,180)
    #vals = ['LXE', 'LXN', 'LXZ']

    # Earthquakes' epicenter
    eq_lat = 0
    eq_lon = 0.5

    n = 0

    # Reading the waveforms
    st = Stream()


    for waveform in all_z_data:
        st += read(waveform)

        st[0].stats.network = src_dep
        st[0].stats.station = '{}'.format(run)
        #st[0].differentiate(method='gradient')

        #comment this line for displacements
        #st[0].stats.location = date
        #print(st[0].stats)
        #st[0].stats['coordinates'] = {'latitude': 0.5, 'longitude': nums[n]}
        #st[0].stats.coordinates['latitude']= '0'
        #st[0].stats.coordinates['longitude'] = '{}'.format(nums[n-1])
        #st[0].stats.coordinates.latitude = 0
        #st[0].stats.coordinates.longitude = nums[n-1]

    #st.differentiate(method='gradient') # for velocity
    #st.differentiate(method='gradient') # for acceleration


    # Calculating distance from SAC headers lat/lon
    # (trace.stats.sac.stla and trace.stats.sac.stlo)

    for tr in st:
        tr.stats.sac['stla'] = 0
        tr.stats.sac['stlo'] = nums[n]
        tr.stats['coordinates'] = {'latitude': 0, 'longitude': nums[n]}

        tr.stats.distance = nums[n]
        n+=1
        #print(n)

        #tr.stats.distance = gps2dist_azimuth(eq_lat, nums[n],
                                             #eq_lat, eq_lon, a=2574700.0)[0]
        #need to convert to Titan radii--NOT EARTH

        # Setting Network name for plot title
        #tr.stats.network = 'TOK'

    #st.filter('bandpass', freqmin=0.1, freqmax=10)

    # Do the section plot..
    # If no customization is done after the section plot command, figure
    # initialization can be left out and also option ".., show=False, fig=fig)" can
    # be omitted, and figure is shown automatically
    fig = plt.figure(1)
    #st.plot(type='section', plot_dx=20e3, recordlength=500,
            #time_down=True, linewidth=.25, grid_linewidth=.25, show=False, fig=fig)
    st.plot(type='section',ev_coord = (0.5,0), dist_degree =True, recordlength=3600,
            time_down=True, linewidth=.50, grid_linewidth=.25, show=False, fig=fig)

    # Plot customization: Add station labels to offset axis
    ax = fig.axes[0]
    #transform = blended_transform_factory(ax.transData, ax.transAxes)
    #for tr in st:
        #ax.text(tr.stats.distance**-1e3, 1.0, tr.stats.station, rotation=0,
                #a="bottom", ha="center", transform=transform, zorder=10)
    #plt.axvline(x=40, color='red', linestyle='--')
    #plt.axhline(y=770.16, color='red', linestyle='--')

    fig.set_dpi(200.0)
    #plt.title('{} -MXE--DISPLACEMENT'.format(run))
    plt.title(f"Depth = {src_dep}, T_b={tb}K, Shell_thickness = {shell_dep}, orientation={orientation} ")
    plt.ylabel("time/seconds")
    plt.ylim(3500,0)
    plt.xlim(0,180)


    plt.gca().invert_yaxis()
    #plt.show()
    plt.savefig(f'./RECORD_SECTIONS/{src_dep}/{shell_dep}_{tb}K_{src_dep}_{orientation}.png')
######################################
